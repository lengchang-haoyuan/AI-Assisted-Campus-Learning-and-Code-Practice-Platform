"""本轮 CR 专用 MySQL 补验：必须是已授权的空隔离库，不建库或清空已有数据。"""
import argparse
import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
import json
from secrets import token_hex, token_urlsafe
from threading import Event, Thread
from typing import Any

import httpx
from sqlalchemy import event, func, select
from sqlalchemy.orm import Session, sessionmaker

from app.api.deps import get_current_user
from app.core.config import SecuritySettings
from app.core.database import get_engine, get_session_factory
from app.core.exceptions import AuthenticationRequiredError, ConflictError
from app.core.security import SecurityService
from app.main import create_app
from app.models.campus import CampusMembership, CampusRole, MembershipStatus
from app.models.enums import LearningPlanStatus, TaskStatus
from app.models.learning import DailyTask, LearningPlan
from app.models.submission import Feedback, FeedbackDecision
from app.models.teaching import ClassMembership, ClassMembershipStatus, ClassMemberRole, TeachingAssignment
from app.models.user import User
from app.repositories.campus import CampusRepository
from app.repositories.learning import LearningRepository
from app.repositories.submission import SubmissionRepository
from app.repositories.teaching import TeachingRepository
from app.services.auth import AuthService
from app.services.campus import CampusService
from app.services.learning import LearningService, PlanUpdateData, TaskCreateData, RecordUpdateData
from app.services.submission import SubmissionService
from app.services.teaching import TeachingService
from scripts.verify_integration import configure_isolated_database, cleanup


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


@dataclass
class Worker:
    factory: sessionmaker[Session]
    operation: Callable[[Session], Any]
    ready: Event = field(default_factory=Event)
    done: Event = field(default_factory=Event)
    error: BaseException | None = None
    thread: Thread = field(init=False)

    def __post_init__(self) -> None:
        self.thread = Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self) -> None:
        try:
            with self.factory() as session:
                session.connection()
                self.ready.set()
                self.operation(session)
        except BaseException as exc:
            self.error = exc
        finally:
            self.ready.set()
            self.done.set()

    def join(self) -> None:
        self.thread.join(timeout=15)
        require(not self.thread.is_alive(), "并发线程未在有界期限内结束")


def identity(session, user_id):
    return AuthService._to_identity(session.get(User, user_id))


def plan_checks(factory, student_id):
    with factory() as session:
        plan = LearningPlan(user_id=student_id, title='199/200 边界', status=LearningPlanStatus.ACTIVE, progress=100)
        session.add(plan); session.flush()
        tasks = [DailyTask(user_id=student_id, plan_id=plan.id, title=f'任务{i}', scheduled_date=date.today(),
                           status=TaskStatus.COMPLETED if i < 199 else TaskStatus.PENDING) for i in range(200)]
        session.add_all(tasks); session.commit()
        plan_id, last_task = plan.id, tasks[-1].id
        try:
            LearningService(LearningRepository(session)).update_plan(plan_id, student_id,
                PlanUpdateData({'status': LearningPlanStatus.COMPLETED}))
        except ConflictError:
            session.rollback()
        else:
            raise AssertionError('199/200 被错误接受')
        session.get(DailyTask, last_task).status = TaskStatus.COMPLETED
        session.commit()
    at_plan_lock = Event()
    with factory() as holder:
        LearningRepository(holder).get_plan(plan_id, for_update=True)
        def create_task(session):
            connection = session.connection()
            def mark(_connection, _cursor, sql, _params, _context, _many):
                if 'from learning_plans' in sql.lower() and 'for update' in sql.lower():
                    at_plan_lock.set()
            event.listen(connection, 'before_cursor_execute', mark)
            data = TaskCreateData(title='不能追加', description=None, priority='medium', scheduled_date=date.today(),
                                  start_time=None, end_time=None, estimated_minutes=1, plan_id=plan_id, project_id=None)
            return LearningService(LearningRepository(session)).create_task(student_id, data)
        worker = Worker(factory, create_task)
        try:
            require(at_plan_lock.wait(5) and not worker.done.wait(0.2), '任务变更未等待计划行锁')
            LearningService(LearningRepository(holder)).update_plan(plan_id, student_id,
                PlanUpdateData({'status': LearningPlanStatus.COMPLETED}))
        finally:
            holder.rollback(); worker.join()
        require(isinstance(worker.error, ConflictError), '计划提交完成后仍追加了任务')
    with factory() as session:
        require(session.scalar(select(func.count(DailyTask.id)).where(DailyTask.plan_id == plan_id)) == 200,
                '拒绝后任务集合已变化')
    print(json.dumps({'cr6a_mysql': 'passed', 'rounding_rejected': True, 'plan_task_race': True}))


def teaching_checks(factory, student_id, suffix, user_ids):
    security = SecurityService(SecuritySettings(jwt_secret=token_urlsafe(48)))
    with factory() as session:
        admin = User(username=f'l4_verify_{suffix}_admin', email=f'{suffix}-admin@example.invalid', password_hash='fictional-unused')
        teacher = User(username=f'l4_verify_{suffix}_teacher', email=f'{suffix}-teacher@example.invalid', password_hash='fictional-unused')
        session.add_all([admin, teacher]); session.commit()
        admin_id, teacher_id = admin.id, teacher.id
        user_ids.extend([admin_id, teacher_id])
        campus = CampusService(CampusRepository(session), security)
        campus.initialize_first_admin(user_id=admin_id, reason='CR isolated verification')
        for user_id, role in [(teacher_id, CampusRole.TEACHER), (student_id, CampusRole.STUDENT)]:
            _, token = campus.issue_invitation(identity(session, admin_id), target_user_id=user_id,
                target_email=None, role=role, expires_in_hours=1, reason='CR verified fixture')
            campus.redeem_invitation(identity(session, user_id), token=token)
        teaching = TeachingService(TeachingRepository(session))
        teacher_identity = identity(session, teacher_id)
        student_identity = identity(session, student_id)
        classroom = teaching.create_class(teacher_identity, name='CR隔离班级', course_title='项目实践', term_label='2026秋')
        member = teaching.add_member(teacher_identity, class_id=classroom.id,
            campus_membership_id=session.scalar(select(CampusMembership.id).where(CampusMembership.user_id == student_id)),
            member_role=ClassMemberRole.STUDENT)
        assignment = teaching.create_assignment(teacher_identity, class_id=classroom.id, title='CR空值验证',
            instructions='完成任务并提交验证证据。', learning_objectives=['理解验证'], acceptance_criteria=['保存证据'],
            due_at=datetime.now(UTC) + timedelta(days=2), source_project_id=None)
        application = create_app()
        application.dependency_overrides[get_current_user] = lambda: teacher_identity
        async def invalid_nulls():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=application), base_url='http://test') as client:
                for key in ('title', 'instructions', 'learning_objectives', 'acceptance_criteria'):
                    response = await client.patch(f'/api/v1/campus/assignments/{assignment.id}',
                        json={'expected_revision': assignment.revision, key: None})
                    require(response.status_code == 422, 'null 请求未在提交前拒绝')
                for endpoint in (f'/campus/assignments/{assignment.id}', f'/campus/classes/{classroom.id}/assignments'):
                    require((await client.get('/api/v1' + endpoint)).status_code == 200, 'null 拒绝后详情或列表不可读')
        asyncio.run(invalid_nulls())
        session.expire_all()
        persisted = session.get(TeachingAssignment, assignment.id)
        require(persisted.revision == assignment.revision and persisted.learning_objectives == ['理解验证'], 'null 部分保存')
        teaching.publish_assignment(teacher_identity, assignment_id=assignment.id, expected_revision=assignment.revision)
        submissions = SubmissionService(SubmissionRepository(session))
        submitted, _ = submissions.submit(student_identity, assignment_id=assignment.id,
            request_key=f'cr_{suffix}', expected_latest_version=0, summary='虚构验证样本',
            repository_url=None, repository_ref=None, source_project_id=None)
        feedback, _ = submissions.feedback(teacher_identity, submission_id=submitted['id'], version_number=1,
            expected_revision=submitted['revision'], decision=FeedbackDecision.ACCEPT, comment='已核对虚构样本')
        record_id = session.get(Feedback, feedback['id']).learning_record_id
        learning = LearningService(LearningRepository(session))
        record = learning.get_record(record_id, student_id)
        require(record.duration_minutes is None and record.record_metadata['source'] == 'teaching_submission', '真实反馈来源丢失')
        try:
            learning.update_record(record_id, student_id, RecordUpdateData({'title': '不允许'}))
        except ConflictError:
            session.rollback()
        else:
            raise AssertionError('真实教学记录可被编辑')
        application.dependency_overrides[get_current_user] = lambda: student_identity
        async def forged_metadata():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=application), base_url='http://test') as client:
                response = await client.post('/api/v1/learning/records', json={
                    'title': '伪造来源', 'record_type': 'study', 'duration_minutes': 1,
                    'record_metadata': {'source': 'teaching_submission', 'submission_id': 999, 'version_number': 1}})
                require(response.status_code == 422, '伪造来源请求未拒绝')
        asyncio.run(forged_metadata())
        membership = session.scalar(select(CampusMembership).where(CampusMembership.user_id == student_id))
        original_id = membership.id
        campus.update_account(identity(session, admin_id), user_id=student_id, reason='重新核验测试',
            expected_revision=membership.revision, expected_auth_version=None, role=None,
            campus_status=MembershipStatus.REVOKED, account_enabled=None)
        teaching.update_member(teacher_identity, class_id=classroom.id, member_id=member.id,
            expected_revision=member.revision, status=ClassMembershipStatus.REMOVED)
        _, token = campus.issue_invitation(identity(session, admin_id), target_user_id=student_id,
            target_email=None, role=CampusRole.STUDENT, expires_in_hours=1, reason='重新核验通过')
        stale = identity(session, student_id)
    def redeem(session):
        return CampusService(CampusRepository(session), security).redeem_invitation(stale, token=token)
    gate = Event()
    def simultaneous(session):
        require(gate.wait(5), '兑换屏障未释放'); return redeem(session)
    workers = [Worker(factory, simultaneous), Worker(factory, simultaneous)]
    try:
        for worker in workers: require(worker.ready.wait(5), '兑换连接未就绪')
    finally:
        gate.set()
        for worker in workers: worker.join()
    require(sum(w.error is None for w in workers) == 1, '双兑换成功次数不为一')
    require(sum(isinstance(w.error, AuthenticationRequiredError) for w in workers) == 1, '旧会话未失效')
    with factory() as session:
        membership = session.scalar(select(CampusMembership).where(CampusMembership.user_id == student_id))
        require(membership.id == original_id and membership.status == MembershipStatus.ACTIVE, '未复用成员恢复身份')
        require(session.get(ClassMembership, member.id).status == ClassMembershipStatus.REMOVED, '自动恢复了班级成员')
        require(session.scalar(select(func.count(CampusMembership.id)).where(CampusMembership.user_id == student_id)) == 1,
                '恢复产生重复身份')
    print(json.dumps({'cr5_mysql': 'passed', 'cr6b_mysql': 'passed', 'cr7_mysql': 'passed',
                      'null_revision_unchanged': True, 'real_feedback_relation': True,
                      'double_redeem_successes': 1, 'membership_reused': True, 'removed_class_member_unchanged': True}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', required=True)
    args = parser.parse_args()
    require(args.database == 'scholarhub_l4_20261016_cr1', '只允许本轮已确认的专用库')
    configure_isolated_database(args.database, initialize=False)
    @event.listens_for(get_engine(), 'checkout')
    def bound_locks(connection, _record, _proxy):
        with connection.cursor() as cursor: cursor.execute('SET SESSION innodb_lock_wait_timeout=5')
    factory = get_session_factory()
    suffix = token_hex(5)
    user_ids = []
    try:
        with factory() as session:
            student = User(username=f'l4_verify_{suffix}_student', email=f'{suffix}-student@example.invalid',
                           password_hash='fictional-unused')
            session.add(student)
            session.commit()
            student_id = student.id
        user_ids.append(student_id)
        plan_checks(factory, student_id)
        teaching_checks(factory, student_id, suffix, user_ids)
        print(json.dumps({'cr_mysql_supplement': 'passed'}))
    finally:
        cleanup(user_ids, f'p15_{suffix}', suffix)
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(json.dumps({'cr_mysql_supplement': 'failed', 'error_type': type(exc).__name__,
                          'reason': str(exc) if isinstance(exc, (AssertionError, ConflictError)) else '未输出连接或SQL参数'}))
        raise SystemExit(1) from None
