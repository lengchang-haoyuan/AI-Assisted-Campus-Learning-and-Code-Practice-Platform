-- ScholarHub P01 initial schema for MySQL 8.0+
-- Storage convention: all DATETIME(6) values are UTC. API datetimes include an offset.
-- This script is intentionally non-destructive and is intended for an empty database.

SET NAMES utf8mb4 COLLATE utf8mb4_0900_ai_ci;
SET time_zone = '+00:00';

CREATE DATABASE IF NOT EXISTS scholarhub
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_0900_ai_ci;

USE scholarhub;

CREATE TABLE users (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    username VARCHAR(50) NOT NULL,
    email VARCHAR(255) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    auth_version INT NOT NULL DEFAULT 0,
    avatar_url VARCHAR(500) NULL,
    bio TEXT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_users PRIMARY KEY (id),
    CONSTRAINT uq_users_username UNIQUE (username),
    CONSTRAINT uq_users_email UNIQUE (email),
    CONSTRAINT ck_users_auth_version_nonnegative CHECK (auth_version >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE campus_memberships (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    user_id BIGINT UNSIGNED NOT NULL,
    `role` VARCHAR(32) NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'active',
    verified_by_user_id BIGINT UNSIGNED NOT NULL,
    verified_at DATETIME(6) NOT NULL,
    revision INT NOT NULL DEFAULT 1,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_campus_memberships PRIMARY KEY (id),
    CONSTRAINT uq_campus_memberships_user_id UNIQUE (user_id),
    CONSTRAINT fk_campus_memberships_user_id_users FOREIGN KEY (user_id)
        REFERENCES users (id) ON DELETE RESTRICT,
    CONSTRAINT fk_campus_memberships_verified_by_user_id_users
        FOREIGN KEY (verified_by_user_id) REFERENCES users (id) ON DELETE RESTRICT,
    CONSTRAINT ck_campus_memberships_campus_role CHECK (
        `role` IN ('student', 'teacher', 'administrator')
    ),
    CONSTRAINT ck_campus_memberships_campus_membership_status CHECK (
        status IN ('active', 'suspended', 'revoked')
    ),
    INDEX ix_campus_memberships_status_role_id (status, `role`, id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE campus_invitations (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    issued_by_user_id BIGINT UNSIGNED NOT NULL,
    target_user_id BIGINT UNSIGNED NULL,
    target_email VARCHAR(255) NULL,
    `role` VARCHAR(32) NOT NULL,
    token_digest BINARY(32) NOT NULL,
    expires_at DATETIME(6) NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'pending',
    consumed_by_user_id BIGINT UNSIGNED NULL,
    consumed_at DATETIME(6) NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_campus_invitations PRIMARY KEY (id),
    CONSTRAINT uq_campus_invitations_token_digest UNIQUE (token_digest),
    CONSTRAINT fk_campus_invitations_issued_by_user_id_users
        FOREIGN KEY (issued_by_user_id) REFERENCES users (id) ON DELETE RESTRICT,
    CONSTRAINT fk_campus_invitations_target_user_id_users
        FOREIGN KEY (target_user_id) REFERENCES users (id) ON DELETE RESTRICT,
    CONSTRAINT fk_campus_invitations_consumed_by_user_id_users
        FOREIGN KEY (consumed_by_user_id) REFERENCES users (id) ON DELETE RESTRICT,
    CONSTRAINT ck_campus_invitations_target_identity CHECK (
        (target_user_id IS NULL) <> (target_email IS NULL)
    ),
    CONSTRAINT ck_campus_invitations_invited_role CHECK (
        `role` IN ('student', 'teacher')
    ),
    CONSTRAINT ck_campus_invitations_campus_invitation_role CHECK (
        `role` IN ('student', 'teacher', 'administrator')
    ),
    CONSTRAINT ck_campus_invitations_campus_invitation_status CHECK (
        status IN ('pending', 'consumed', 'revoked', 'expired')
    ),
    INDEX ix_campus_invitations_status_expires (status, expires_at),
    INDEX ix_campus_invitations_issuer_created (issued_by_user_id, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE password_resets (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    user_id BIGINT UNSIGNED NOT NULL,
    issued_by_user_id BIGINT UNSIGNED NOT NULL,
    token_digest BINARY(32) NOT NULL,
    expires_at DATETIME(6) NOT NULL,
    consumed_at DATETIME(6) NULL,
    revoked_at DATETIME(6) NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_password_resets PRIMARY KEY (id),
    CONSTRAINT uq_password_resets_token_digest UNIQUE (token_digest),
    CONSTRAINT fk_password_resets_user_id_users FOREIGN KEY (user_id)
        REFERENCES users (id) ON DELETE RESTRICT,
    CONSTRAINT fk_password_resets_issued_by_user_id_users
        FOREIGN KEY (issued_by_user_id) REFERENCES users (id) ON DELETE RESTRICT,
    CONSTRAINT ck_password_resets_single_terminal_state CHECK (
        consumed_at IS NULL OR revoked_at IS NULL
    ),
    INDEX ix_password_resets_user_expires (user_id, expires_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE account_audits (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    actor_user_id BIGINT UNSIGNED NOT NULL,
    target_user_id BIGINT UNSIGNED NULL,
    action VARCHAR(50) NOT NULL,
    outcome VARCHAR(16) NOT NULL,
    reason VARCHAR(500) NULL,
    occurred_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_account_audits PRIMARY KEY (id),
    CONSTRAINT fk_account_audits_actor_user_id_users FOREIGN KEY (actor_user_id)
        REFERENCES users (id) ON DELETE RESTRICT,
    CONSTRAINT fk_account_audits_target_user_id_users FOREIGN KEY (target_user_id)
        REFERENCES users (id) ON DELETE RESTRICT,
    INDEX ix_account_audits_actor_occurred (actor_user_id, occurred_at),
    INDEX ix_account_audits_target_occurred (target_user_id, occurred_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE projects (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    owner_id BIGINT UNSIGNED NOT NULL,
    name VARCHAR(120) NOT NULL,
    description TEXT NULL,
    difficulty VARCHAR(16) NOT NULL DEFAULT 'beginner',
    status VARCHAR(20) NOT NULL DEFAULT 'not_started',
    language VARCHAR(100) NULL,
    framework VARCHAR(100) NULL,
    frontend VARCHAR(100) NULL,
    backend VARCHAR(100) NULL,
    `database` VARCHAR(100) NULL,
    requirements JSON NULL,
    output_requirement TEXT NULL,
    context_data JSON NULL,
    cover_url VARCHAR(500) NULL,
    repository_url VARCHAR(500) NULL,
    result_summary TEXT NULL,
    progress SMALLINT UNSIGNED NOT NULL DEFAULT 0,
    is_published BOOLEAN NOT NULL DEFAULT FALSE,
    published_at DATETIME(6) NULL,
    completed_at DATETIME(6) NULL,
    view_count BIGINT UNSIGNED NOT NULL DEFAULT 0,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_projects PRIMARY KEY (id),
    CONSTRAINT fk_projects_owner_id_users FOREIGN KEY (owner_id)
        REFERENCES users (id) ON DELETE RESTRICT,
    CONSTRAINT ck_projects_project_difficulty CHECK (
        difficulty IN ('beginner', 'intermediate', 'advanced')
    ),
    CONSTRAINT ck_projects_project_status CHECK (
        status IN ('not_started', 'in_progress', 'completed', 'published', 'archived')
    ),
    CONSTRAINT ck_projects_progress_range CHECK (progress BETWEEN 0 AND 100),
    INDEX ix_projects_owner_status (owner_id, status),
    INDEX ix_projects_published_created (is_published, created_at),
    INDEX ix_projects_created_at (created_at),
    INDEX ix_projects_completed_at (completed_at),
    INDEX ix_projects_published_at (published_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE tags (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    name VARCHAR(50) NOT NULL,
    slug VARCHAR(64) NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_tags PRIMARY KEY (id),
    CONSTRAINT uq_tags_name UNIQUE (name),
    CONSTRAINT uq_tags_slug UNIQUE (slug)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE project_tags (
    project_id BIGINT UNSIGNED NOT NULL,
    tag_id BIGINT UNSIGNED NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_project_tags PRIMARY KEY (project_id, tag_id),
    CONSTRAINT fk_project_tags_project_id_projects FOREIGN KEY (project_id)
        REFERENCES projects (id) ON DELETE CASCADE,
    CONSTRAINT fk_project_tags_tag_id_tags FOREIGN KEY (tag_id)
        REFERENCES tags (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE comments (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    project_id BIGINT UNSIGNED NOT NULL,
    user_id BIGINT UNSIGNED NOT NULL,
    content TEXT NOT NULL,
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    deleted_at DATETIME(6) NULL,
    moderation_status VARCHAR(16) NOT NULL DEFAULT 'visible',
    moderated_at DATETIME(6) NULL,
    revision INT NOT NULL DEFAULT 1,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_comments PRIMARY KEY (id),
    CONSTRAINT fk_comments_project_id_projects FOREIGN KEY (project_id)
        REFERENCES projects (id) ON DELETE CASCADE,
    CONSTRAINT fk_comments_user_id_users FOREIGN KEY (user_id)
        REFERENCES users (id) ON DELETE RESTRICT,
    CONSTRAINT ck_comments_comment_moderation_status CHECK (
        moderation_status IN ('visible', 'hidden')
    ),
    INDEX ix_comments_project_created (project_id, created_at),
    INDEX ix_comments_project_moderation_created (
        project_id, moderation_status, created_at, id
    ),
    INDEX ix_comments_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE likes (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    user_id BIGINT UNSIGNED NOT NULL,
    project_id BIGINT UNSIGNED NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_likes PRIMARY KEY (id),
    CONSTRAINT uq_likes_user_project UNIQUE (user_id, project_id),
    CONSTRAINT fk_likes_user_id_users FOREIGN KEY (user_id)
        REFERENCES users (id) ON DELETE CASCADE,
    CONSTRAINT fk_likes_project_id_projects FOREIGN KEY (project_id)
        REFERENCES projects (id) ON DELETE CASCADE,
    INDEX ix_likes_project_created (project_id, created_at),
    INDEX ix_likes_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE favorites (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    user_id BIGINT UNSIGNED NOT NULL,
    project_id BIGINT UNSIGNED NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_favorites PRIMARY KEY (id),
    CONSTRAINT uq_favorites_user_project UNIQUE (user_id, project_id),
    CONSTRAINT fk_favorites_user_id_users FOREIGN KEY (user_id)
        REFERENCES users (id) ON DELETE CASCADE,
    CONSTRAINT fk_favorites_project_id_projects FOREIGN KEY (project_id)
        REFERENCES projects (id) ON DELETE CASCADE,
    INDEX ix_favorites_project_created (project_id, created_at),
    INDEX ix_favorites_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE project_views (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    project_id BIGINT UNSIGNED NOT NULL,
    user_id BIGINT UNSIGNED NOT NULL,
    viewed_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_project_views PRIMARY KEY (id),
    CONSTRAINT fk_project_views_project_id_projects FOREIGN KEY (project_id)
        REFERENCES projects (id) ON DELETE CASCADE,
    CONSTRAINT fk_project_views_user_id_users FOREIGN KEY (user_id)
        REFERENCES users (id) ON DELETE RESTRICT,
    INDEX ix_project_views_viewed_user (viewed_at, user_id),
    INDEX ix_project_views_project_viewed (project_id, viewed_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE community_publications (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    project_id BIGINT UNSIGNED NULL,
    owner_user_id BIGINT UNSIGNED NOT NULL,
    kind VARCHAR(24) NOT NULL DEFAULT 'work',
    status VARCHAR(24) NOT NULL,
    public_version_number INT NULL,
    pending_version_number INT NULL,
    revision INT NOT NULL DEFAULT 1,
    submitted_at DATETIME(6) NULL,
    reviewed_at DATETIME(6) NULL,
    published_at DATETIME(6) NULL,
    withdrawn_at DATETIME(6) NULL,
    taken_down_at DATETIME(6) NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_community_publications PRIMARY KEY (id),
    CONSTRAINT uq_community_publications_project_id UNIQUE (project_id),
    CONSTRAINT fk_publication_project FOREIGN KEY (project_id)
        REFERENCES projects (id) ON DELETE SET NULL,
    CONSTRAINT fk_publication_owner FOREIGN KEY (owner_user_id)
        REFERENCES users (id) ON DELETE RESTRICT,
    CONSTRAINT ck_community_publications_community_publication_kind CHECK (
        kind IN ('work', 'practice_template')
    ),
    CONSTRAINT ck_community_publications_community_publication_status CHECK (
        status IN (
            'legacy_review_required', 'pending_review', 'approved',
            'returned', 'withdrawn', 'taken_down'
        )
    ),
    INDEX ix_publication_status_submitted (status, submitted_at, id),
    INDEX ix_publication_owner_updated (owner_user_id, updated_at, id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE community_publication_versions (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    publication_id BIGINT UNSIGNED NOT NULL,
    version_number INT NOT NULL,
    request_key VARCHAR(64) NOT NULL,
    project_updated_at DATETIME(6) NOT NULL,
    kind VARCHAR(24) NOT NULL,
    name VARCHAR(120) NOT NULL,
    description TEXT NULL,
    difficulty VARCHAR(16) NOT NULL,
    project_status VARCHAR(20) NOT NULL,
    language VARCHAR(100) NULL,
    framework VARCHAR(100) NULL,
    frontend VARCHAR(100) NULL,
    backend VARCHAR(100) NULL,
    `database` VARCHAR(100) NULL,
    repository_url VARCHAR(500) NULL,
    tag_names JSON NOT NULL,
    attribution VARCHAR(160) NULL,
    source_license_statement VARCHAR(500) NULL,
    ai_assistance_statement VARCHAR(1000) NULL,
    human_review_statement VARCHAR(1000) NULL,
    submitted_at DATETIME(6) NOT NULL,
    CONSTRAINT pk_community_publication_versions PRIMARY KEY (id),
    CONSTRAINT uq_publication_version UNIQUE (publication_id, version_number),
    CONSTRAINT uq_publication_request UNIQUE (publication_id, request_key),
    CONSTRAINT fk_publication_version_publication FOREIGN KEY (publication_id)
        REFERENCES community_publications (id) ON DELETE RESTRICT,
    CONSTRAINT ck_community_publication_versions_positive_version CHECK (
        version_number >= 1
    ),
    CONSTRAINT ck_community_publication_versions_publication_version_kind CHECK (
        kind IN ('work', 'practice_template')
    ),
    CONSTRAINT ck_community_publication_versions_publication_project_difficulty CHECK (
        difficulty IN ('beginner', 'intermediate', 'advanced')
    ),
    CONSTRAINT ck_community_publication_versions_publication_project_status CHECK (
        project_status IN ('not_started', 'in_progress', 'completed', 'published', 'archived')
    ),
    INDEX ix_publication_version_submitted (submitted_at, id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

ALTER TABLE community_publications
    ADD CONSTRAINT fk_publication_public_version
        FOREIGN KEY (id, public_version_number)
        REFERENCES community_publication_versions (publication_id, version_number)
        ON DELETE RESTRICT,
    ADD CONSTRAINT fk_publication_pending_version
        FOREIGN KEY (id, pending_version_number)
        REFERENCES community_publication_versions (publication_id, version_number)
        ON DELETE RESTRICT;

CREATE TABLE community_governance_actions (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    actor_user_id BIGINT UNSIGNED NOT NULL,
    target_owner_user_id BIGINT UNSIGNED NOT NULL,
    publication_id BIGINT UNSIGNED NULL,
    publication_version_number INT NULL,
    comment_id BIGINT UNSIGNED NULL,
    action VARCHAR(24) NOT NULL,
    from_status VARCHAR(32) NULL,
    to_status VARCHAR(32) NOT NULL,
    reason VARCHAR(500) NOT NULL,
    target_excerpt TEXT NOT NULL,
    occurred_at DATETIME(6) NOT NULL,
    CONSTRAINT pk_community_governance_actions PRIMARY KEY (id),
    CONSTRAINT fk_governance_action_actor FOREIGN KEY (actor_user_id)
        REFERENCES users (id) ON DELETE RESTRICT,
    CONSTRAINT fk_governance_action_owner FOREIGN KEY (target_owner_user_id)
        REFERENCES users (id) ON DELETE RESTRICT,
    CONSTRAINT fk_governance_action_version
        FOREIGN KEY (publication_id, publication_version_number)
        REFERENCES community_publication_versions (publication_id, version_number)
        ON DELETE RESTRICT,
    CONSTRAINT fk_governance_action_comment FOREIGN KEY (comment_id)
        REFERENCES comments (id) ON DELETE RESTRICT,
    CONSTRAINT ck_community_governance_actions_single_target CHECK (
        (publication_id IS NOT NULL AND publication_version_number IS NOT NULL AND comment_id IS NULL)
        OR (publication_id IS NULL AND publication_version_number IS NULL AND comment_id IS NOT NULL)
    ),
    CONSTRAINT ck_community_governance_actions_community_governance_action CHECK (
        action IN (
            'apply', 'approve', 'return', 'withdraw', 'take_down',
            'restore', 'hide_comment', 'restore_comment'
        )
    ),
    INDEX ix_governance_action_publication_time (publication_id, occurred_at, id),
    INDEX ix_governance_action_comment_time (comment_id, occurred_at, id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE community_governance_cases (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    case_type VARCHAR(16) NOT NULL,
    opened_by_user_id BIGINT UNSIGNED NOT NULL,
    target_owner_user_id BIGINT UNSIGNED NOT NULL,
    request_key VARCHAR(64) NOT NULL,
    publication_id BIGINT UNSIGNED NULL,
    publication_version_number INT NULL,
    comment_id BIGINT UNSIGNED NULL,
    target_action_id BIGINT UNSIGNED NULL,
    reason VARCHAR(500) NOT NULL,
    target_excerpt TEXT NOT NULL,
    status VARCHAR(16) NOT NULL DEFAULT 'pending',
    resolution_reason VARCHAR(500) NULL,
    reviewed_by_user_id BIGINT UNSIGNED NULL,
    resolved_action_id BIGINT UNSIGNED NULL,
    resolved_at DATETIME(6) NULL,
    revision INT NOT NULL DEFAULT 1,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_community_governance_cases PRIMARY KEY (id),
    CONSTRAINT uq_governance_case_publication UNIQUE (
        opened_by_user_id, case_type, publication_id, publication_version_number
    ),
    CONSTRAINT uq_governance_case_comment UNIQUE (
        opened_by_user_id, case_type, comment_id
    ),
    CONSTRAINT uq_governance_case_action UNIQUE (
        opened_by_user_id, case_type, target_action_id
    ),
    CONSTRAINT uq_governance_case_request UNIQUE (opened_by_user_id, request_key),
    CONSTRAINT fk_governance_case_opener FOREIGN KEY (opened_by_user_id)
        REFERENCES users (id) ON DELETE RESTRICT,
    CONSTRAINT fk_governance_case_owner FOREIGN KEY (target_owner_user_id)
        REFERENCES users (id) ON DELETE RESTRICT,
    CONSTRAINT fk_governance_case_version
        FOREIGN KEY (publication_id, publication_version_number)
        REFERENCES community_publication_versions (publication_id, version_number)
        ON DELETE RESTRICT,
    CONSTRAINT fk_governance_case_comment FOREIGN KEY (comment_id)
        REFERENCES comments (id) ON DELETE RESTRICT,
    CONSTRAINT fk_governance_case_target_action FOREIGN KEY (target_action_id)
        REFERENCES community_governance_actions (id) ON DELETE RESTRICT,
    CONSTRAINT fk_governance_case_reviewer FOREIGN KEY (reviewed_by_user_id)
        REFERENCES users (id) ON DELETE RESTRICT,
    CONSTRAINT fk_governance_case_result_action FOREIGN KEY (resolved_action_id)
        REFERENCES community_governance_actions (id) ON DELETE RESTRICT,
    CONSTRAINT ck_community_governance_cases_case_target CHECK (
        (case_type = 'report' AND target_action_id IS NULL AND (
            (publication_id IS NOT NULL AND publication_version_number IS NOT NULL AND comment_id IS NULL)
            OR (publication_id IS NULL AND publication_version_number IS NULL AND comment_id IS NOT NULL)
        ))
        OR (case_type = 'appeal' AND publication_id IS NULL
            AND publication_version_number IS NULL AND comment_id IS NULL
            AND target_action_id IS NOT NULL)
    ),
    CONSTRAINT ck_community_governance_cases_community_governance_case_type CHECK (
        case_type IN ('report', 'appeal')
    ),
    CONSTRAINT ck_community_governance_cases_community_governance_case_status CHECK (
        status IN ('pending', 'accepted', 'rejected')
    ),
    INDEX ix_governance_case_status_created (status, created_at, id),
    INDEX ix_governance_case_owner_created (opened_by_user_id, created_at, id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE courses (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    owner_id BIGINT UNSIGNED NOT NULL,
    name VARCHAR(120) NOT NULL,
    code VARCHAR(50) NULL,
    description TEXT NULL,
    instructor VARCHAR(100) NULL,
    schedule_data JSON NULL,
    status VARCHAR(16) NOT NULL DEFAULT 'active',
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_courses PRIMARY KEY (id),
    CONSTRAINT uq_courses_owner_name UNIQUE (owner_id, name),
    CONSTRAINT fk_courses_owner_id_users FOREIGN KEY (owner_id)
        REFERENCES users (id) ON DELETE RESTRICT,
    CONSTRAINT ck_courses_course_status CHECK (
        status IN ('active', 'completed', 'archived')
    ),
    INDEX ix_courses_owner_status (owner_id, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE learning_plans (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    user_id BIGINT UNSIGNED NOT NULL,
    project_id BIGINT UNSIGNED NULL,
    course_id BIGINT UNSIGNED NULL,
    title VARCHAR(160) NOT NULL,
    description TEXT NULL,
    status VARCHAR(16) NOT NULL DEFAULT 'draft',
    start_date DATE NULL,
    end_date DATE NULL,
    goal_data JSON NULL,
    progress SMALLINT UNSIGNED NOT NULL DEFAULT 0,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_learning_plans PRIMARY KEY (id),
    CONSTRAINT fk_learning_plans_user_id_users FOREIGN KEY (user_id)
        REFERENCES users (id) ON DELETE RESTRICT,
    CONSTRAINT fk_learning_plans_project_id_projects FOREIGN KEY (project_id)
        REFERENCES projects (id) ON DELETE SET NULL,
    CONSTRAINT fk_learning_plans_course_id_courses FOREIGN KEY (course_id)
        REFERENCES courses (id) ON DELETE SET NULL,
    CONSTRAINT ck_learning_plans_learning_plan_status CHECK (
        status IN ('draft', 'active', 'completed', 'cancelled')
    ),
    CONSTRAINT ck_learning_plans_valid_date_range CHECK (
        end_date IS NULL OR start_date IS NULL OR end_date >= start_date
    ),
    CONSTRAINT ck_learning_plans_progress_range CHECK (progress BETWEEN 0 AND 100),
    INDEX ix_learning_plans_user_status (user_id, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE daily_tasks (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    user_id BIGINT UNSIGNED NOT NULL,
    plan_id BIGINT UNSIGNED NULL,
    project_id BIGINT UNSIGNED NULL,
    title VARCHAR(160) NOT NULL,
    description TEXT NULL,
    priority VARCHAR(8) NOT NULL DEFAULT 'medium',
    status VARCHAR(16) NOT NULL DEFAULT 'pending',
    scheduled_date DATE NOT NULL,
    start_time TIME NULL,
    end_time TIME NULL,
    estimated_minutes INTEGER UNSIGNED NULL,
    completed_at DATETIME(6) NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_daily_tasks PRIMARY KEY (id),
    CONSTRAINT fk_daily_tasks_user_id_users FOREIGN KEY (user_id)
        REFERENCES users (id) ON DELETE RESTRICT,
    CONSTRAINT fk_daily_tasks_plan_id_learning_plans FOREIGN KEY (plan_id)
        REFERENCES learning_plans (id) ON DELETE SET NULL,
    CONSTRAINT fk_daily_tasks_project_id_projects FOREIGN KEY (project_id)
        REFERENCES projects (id) ON DELETE SET NULL,
    CONSTRAINT ck_daily_tasks_task_priority CHECK (
        priority IN ('low', 'medium', 'high')
    ),
    CONSTRAINT ck_daily_tasks_task_status CHECK (
        status IN ('pending', 'in_progress', 'completed', 'cancelled')
    ),
    CONSTRAINT ck_daily_tasks_estimated_minutes_nonnegative CHECK (
        estimated_minutes IS NULL OR estimated_minutes >= 0
    ),
    CONSTRAINT ck_daily_tasks_valid_time_range CHECK (
        end_time IS NULL OR start_time IS NULL OR end_time > start_time
    ),
    INDEX ix_daily_tasks_user_schedule (user_id, scheduled_date, status),
    INDEX ix_daily_tasks_plan_status (plan_id, status),
    INDEX ix_daily_tasks_completed_at (completed_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE workflows (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    project_id BIGINT UNSIGNED NOT NULL,
    name VARCHAR(120) NOT NULL,
    description TEXT NULL,
    status VARCHAR(16) NOT NULL DEFAULT 'draft',
    version INTEGER UNSIGNED NOT NULL DEFAULT 1,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_workflows PRIMARY KEY (id),
    CONSTRAINT uq_workflows_project_name UNIQUE (project_id, name),
    CONSTRAINT fk_workflows_project_id_projects FOREIGN KEY (project_id)
        REFERENCES projects (id) ON DELETE CASCADE,
    CONSTRAINT ck_workflows_workflow_status CHECK (
        status IN ('draft', 'ready', 'running', 'completed', 'failed', 'stale')
    ),
    CONSTRAINT ck_workflows_version_positive CHECK (version >= 1),
    INDEX ix_workflows_project_status (project_id, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE workflow_nodes (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    workflow_id BIGINT UNSIGNED NOT NULL,
    node_key VARCHAR(64) NOT NULL,
    node_type VARCHAR(50) NOT NULL,
    name VARCHAR(120) NOT NULL,
    position_x NUMERIC(10, 2) NOT NULL DEFAULT 0.00,
    position_y NUMERIC(10, 2) NOT NULL DEFAULT 0.00,
    config JSON NULL,
    input_data JSON NULL,
    output_data JSON NULL,
    status VARCHAR(16) NOT NULL DEFAULT 'pending',
    context_version INTEGER UNSIGNED NOT NULL DEFAULT 1,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_workflow_nodes PRIMARY KEY (id),
    CONSTRAINT uq_nodes_workflow_key UNIQUE (workflow_id, node_key),
    CONSTRAINT uq_nodes_id_workflow UNIQUE (id, workflow_id),
    CONSTRAINT fk_workflow_nodes_workflow_id_workflows FOREIGN KEY (workflow_id)
        REFERENCES workflows (id) ON DELETE CASCADE,
    CONSTRAINT ck_workflow_nodes_workflow_node_status CHECK (
        status IN ('pending', 'running', 'success', 'failed', 'stale')
    ),
    CONSTRAINT ck_workflow_nodes_context_version_positive CHECK (context_version >= 1),
    INDEX ix_workflow_nodes_workflow_status (workflow_id, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE workflow_edges (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    workflow_id BIGINT UNSIGNED NOT NULL,
    source_node_id BIGINT UNSIGNED NOT NULL,
    target_node_id BIGINT UNSIGNED NOT NULL,
    condition_data JSON NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_workflow_edges PRIMARY KEY (id),
    CONSTRAINT uq_edges_workflow_nodes UNIQUE (
        workflow_id, source_node_id, target_node_id
    ),
    CONSTRAINT fk_workflow_edges_workflow_id_workflows FOREIGN KEY (workflow_id)
        REFERENCES workflows (id) ON DELETE CASCADE,
    CONSTRAINT fk_edges_source_node_workflow FOREIGN KEY (source_node_id, workflow_id)
        REFERENCES workflow_nodes (id, workflow_id) ON DELETE CASCADE,
    CONSTRAINT fk_edges_target_node_workflow FOREIGN KEY (target_node_id, workflow_id)
        REFERENCES workflow_nodes (id, workflow_id) ON DELETE CASCADE,
    CONSTRAINT ck_workflow_edges_different_nodes CHECK (
        source_node_id <> target_node_id
    ),
    INDEX ix_workflow_edges_target (workflow_id, target_node_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE workflow_runs (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    workflow_id BIGINT UNSIGNED NOT NULL,
    started_by_id BIGINT UNSIGNED NULL,
    status VARCHAR(16) NOT NULL DEFAULT 'pending',
    context_snapshot JSON NULL,
    error_code VARCHAR(64) NULL,
    error_message VARCHAR(1000) NULL,
    started_at DATETIME(6) NULL,
    finished_at DATETIME(6) NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_workflow_runs PRIMARY KEY (id),
    CONSTRAINT fk_workflow_runs_workflow_id_workflows FOREIGN KEY (workflow_id)
        REFERENCES workflows (id) ON DELETE CASCADE,
    CONSTRAINT fk_workflow_runs_started_by_id_users FOREIGN KEY (started_by_id)
        REFERENCES users (id) ON DELETE SET NULL,
    CONSTRAINT ck_workflow_runs_workflow_run_status CHECK (
        status IN ('pending', 'running', 'completed', 'failed', 'cancelled')
    ),
    INDEX ix_workflow_runs_workflow_created (workflow_id, created_at),
    INDEX ix_workflow_runs_started_by_status (started_by_id, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE ai_requests (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    user_id BIGINT UNSIGNED NOT NULL,
    project_id BIGINT UNSIGNED NULL,
    workflow_run_id BIGINT UNSIGNED NULL,
    provider VARCHAR(50) NOT NULL,
    model VARCHAR(100) NOT NULL,
    request_type VARCHAR(50) NOT NULL,
    status VARCHAR(16) NOT NULL DEFAULT 'pending',
    input_hash VARCHAR(64) NOT NULL,
    input_summary VARCHAR(500) NULL,
    request_metadata JSON NULL,
    prompt_tokens INTEGER UNSIGNED NULL,
    completion_tokens INTEGER UNSIGNED NULL,
    latency_ms INTEGER UNSIGNED NULL,
    error_code VARCHAR(64) NULL,
    error_message VARCHAR(1000) NULL,
    requested_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    finished_at DATETIME(6) NULL,
    CONSTRAINT pk_ai_requests PRIMARY KEY (id),
    CONSTRAINT fk_ai_requests_user_id_users FOREIGN KEY (user_id)
        REFERENCES users (id) ON DELETE RESTRICT,
    CONSTRAINT fk_ai_requests_project_id_projects FOREIGN KEY (project_id)
        REFERENCES projects (id) ON DELETE SET NULL,
    CONSTRAINT fk_ai_requests_workflow_run_id_workflow_runs FOREIGN KEY (workflow_run_id)
        REFERENCES workflow_runs (id) ON DELETE SET NULL,
    CONSTRAINT ck_ai_requests_ai_request_status CHECK (
        status IN ('pending', 'running', 'completed', 'failed')
    ),
    CONSTRAINT ck_ai_requests_prompt_tokens_nonnegative CHECK (
        prompt_tokens IS NULL OR prompt_tokens >= 0
    ),
    CONSTRAINT ck_ai_requests_completion_tokens_nonnegative CHECK (
        completion_tokens IS NULL OR completion_tokens >= 0
    ),
    CONSTRAINT ck_ai_requests_latency_nonnegative CHECK (
        latency_ms IS NULL OR latency_ms >= 0
    ),
    INDEX ix_ai_requests_user_requested (user_id, requested_at),
    INDEX ix_ai_requests_project_status (project_id, status),
    INDEX ix_ai_requests_workflow_run (workflow_run_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE ai_results (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    request_id BIGINT UNSIGNED NOT NULL,
    result_type VARCHAR(50) NOT NULL,
    structured_result JSON NULL,
    text_summary TEXT NULL,
    content_hash VARCHAR(64) NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_ai_results PRIMARY KEY (id),
    CONSTRAINT uq_ai_results_request_id UNIQUE (request_id),
    CONSTRAINT fk_ai_results_request_id_ai_requests FOREIGN KEY (request_id)
        REFERENCES ai_requests (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE learning_records (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    user_id BIGINT UNSIGNED NOT NULL,
    project_id BIGINT UNSIGNED NULL,
    course_id BIGINT UNSIGNED NULL,
    task_id BIGINT UNSIGNED NULL,
    record_type VARCHAR(16) NOT NULL,
    title VARCHAR(160) NOT NULL,
    content TEXT NULL,
    duration_minutes INTEGER UNSIGNED NULL,
    occurred_at DATETIME(6) NOT NULL,
    record_metadata JSON NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_learning_records PRIMARY KEY (id),
    CONSTRAINT fk_learning_records_user_id_users FOREIGN KEY (user_id)
        REFERENCES users (id) ON DELETE RESTRICT,
    CONSTRAINT fk_learning_records_project_id_projects FOREIGN KEY (project_id)
        REFERENCES projects (id) ON DELETE SET NULL,
    CONSTRAINT fk_learning_records_course_id_courses FOREIGN KEY (course_id)
        REFERENCES courses (id) ON DELETE SET NULL,
    CONSTRAINT fk_learning_records_task_id_daily_tasks FOREIGN KEY (task_id)
        REFERENCES daily_tasks (id) ON DELETE SET NULL,
    CONSTRAINT ck_learning_records_record_type CHECK (
        record_type IN ('study', 'project', 'workflow', 'ai', 'course', 'task')
    ),
    CONSTRAINT ck_learning_records_duration_nonnegative CHECK (
        duration_minutes IS NULL OR duration_minutes >= 0
    ),
    INDEX ix_learning_records_user_occurred (user_id, occurred_at),
    INDEX ix_learning_records_project_type (project_id, record_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE learning_reports (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    user_id BIGINT UNSIGNED NOT NULL,
    ai_result_id BIGINT UNSIGNED NULL,
    period_start DATE NOT NULL,
    period_end DATE NOT NULL,
    status VARCHAR(16) NOT NULL DEFAULT 'pending',
    summary TEXT NULL,
    achievements JSON NULL,
    problems JSON NULL,
    suggestions JSON NULL,
    structured_data JSON NULL,
    generated_at DATETIME(6) NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_learning_reports PRIMARY KEY (id),
    CONSTRAINT uq_reports_user_period UNIQUE (user_id, period_start, period_end),
    CONSTRAINT uq_learning_reports_ai_result_id UNIQUE (ai_result_id),
    CONSTRAINT fk_learning_reports_user_id_users FOREIGN KEY (user_id)
        REFERENCES users (id) ON DELETE RESTRICT,
    CONSTRAINT fk_learning_reports_ai_result_id_ai_results FOREIGN KEY (ai_result_id)
        REFERENCES ai_results (id) ON DELETE SET NULL,
    CONSTRAINT ck_learning_reports_report_status CHECK (
        status IN ('pending', 'completed', 'failed')
    ),
    CONSTRAINT ck_learning_reports_valid_period CHECK (period_end >= period_start),
    INDEX ix_learning_reports_user_created (user_id, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

SET time_zone = '+00:00';

CREATE TABLE teaching_classes (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    name VARCHAR(120) NOT NULL,
    course_title VARCHAR(120) NOT NULL,
    term_label VARCHAR(60) NOT NULL,
    status VARCHAR(16) NOT NULL DEFAULT 'active',
    created_by_membership_id BIGINT UNSIGNED NOT NULL,
    revision INT NOT NULL DEFAULT 1,
    archived_at DATETIME(6) NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_teaching_classes PRIMARY KEY (id),
    CONSTRAINT fk_teaching_classes_created_by_membership_id_campus_memberships
        FOREIGN KEY (created_by_membership_id)
        REFERENCES campus_memberships (id) ON DELETE RESTRICT,
    CONSTRAINT ck_teaching_classes_teaching_class_status CHECK (
        status IN ('active', 'archived')
    ),
    INDEX ix_teaching_classes_status_id (status, id),
    INDEX ix_teaching_classes_creator_status (
        created_by_membership_id, status
    )
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE class_memberships (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    class_id BIGINT UNSIGNED NOT NULL,
    campus_membership_id BIGINT UNSIGNED NOT NULL,
    member_role VARCHAR(16) NOT NULL,
    status VARCHAR(16) NOT NULL DEFAULT 'active',
    joined_by_membership_id BIGINT UNSIGNED NOT NULL,
    joined_at DATETIME(6) NOT NULL,
    left_at DATETIME(6) NULL,
    revision INT NOT NULL DEFAULT 1,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_class_memberships PRIMARY KEY (id),
    CONSTRAINT uq_class_member_class UNIQUE (id, class_id),
    CONSTRAINT uq_class_memberships_class_campus_membership
        UNIQUE (class_id, campus_membership_id),
    CONSTRAINT fk_class_memberships_class_id_teaching_classes
        FOREIGN KEY (class_id)
        REFERENCES teaching_classes (id) ON DELETE RESTRICT,
    CONSTRAINT fk_class_memberships_campus_membership_id_campus_memberships
        FOREIGN KEY (campus_membership_id)
        REFERENCES campus_memberships (id) ON DELETE RESTRICT,
    CONSTRAINT fk_class_memberships_joined_by_membership_id_campus_memberships
        FOREIGN KEY (joined_by_membership_id)
        REFERENCES campus_memberships (id) ON DELETE RESTRICT,
    CONSTRAINT ck_class_memberships_class_member_role CHECK (
        member_role IN ('teacher', 'student')
    ),
    CONSTRAINT ck_class_memberships_class_membership_status CHECK (
        status IN ('active', 'left', 'removed')
    ),
    INDEX ix_class_memberships_member_status_class (
        campus_membership_id, status, class_id
    ),
    INDEX ix_class_memberships_class_status_role (
        class_id, status, member_role
    )
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE teaching_assignments (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    class_id BIGINT UNSIGNED NOT NULL,
    created_by_class_membership_id BIGINT UNSIGNED NOT NULL,
    title VARCHAR(160) NOT NULL,
    instructions TEXT NOT NULL,
    learning_objectives JSON NOT NULL,
    acceptance_criteria JSON NOT NULL,
    due_at DATETIME(6) NULL,
    status VARCHAR(16) NOT NULL DEFAULT 'draft',
    source_project_id BIGINT UNSIGNED NULL,
    source_project_snapshot JSON NULL,
    revision INT NOT NULL DEFAULT 1,
    published_at DATETIME(6) NULL,
    closed_at DATETIME(6) NULL,
    archived_at DATETIME(6) NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_teaching_assignments PRIMARY KEY (id),
    CONSTRAINT uq_assignment_class UNIQUE (id, class_id),
    CONSTRAINT fk_teaching_assignments_class_id_teaching_classes
        FOREIGN KEY (class_id)
        REFERENCES teaching_classes (id) ON DELETE RESTRICT,
    CONSTRAINT fk_teaching_assignments_creator_member
        FOREIGN KEY (created_by_class_membership_id)
        REFERENCES class_memberships (id) ON DELETE RESTRICT,
    CONSTRAINT fk_teaching_assignments_source_project_id_projects
        FOREIGN KEY (source_project_id)
        REFERENCES projects (id) ON DELETE SET NULL,
    CONSTRAINT ck_teaching_assignments_teaching_assignment_status CHECK (
        status IN ('draft', 'published', 'closed', 'archived')
    ),
    INDEX ix_teaching_assignments_class_status_due (
        class_id, status, due_at, id
    ),
    INDEX ix_teaching_assignments_class_published (
        class_id, published_at, id
    )
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE submissions (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    class_id BIGINT UNSIGNED NOT NULL,
    assignment_id BIGINT UNSIGNED NOT NULL,
    student_membership_id BIGINT UNSIGNED NOT NULL,
    assignment_title VARCHAR(160) NOT NULL,
    assignment_due_at DATETIME(6) NOT NULL,
    latest_version_number INT NULL,
    revision INT NOT NULL DEFAULT 1,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6),
    CONSTRAINT pk_submissions PRIMARY KEY (id),
    CONSTRAINT uq_submission_student UNIQUE (assignment_id, student_membership_id),
    CONSTRAINT uq_submission_class UNIQUE (id, class_id),
    CONSTRAINT fk_submission_assignment FOREIGN KEY (assignment_id, class_id)
        REFERENCES teaching_assignments (id, class_id) ON DELETE RESTRICT,
    CONSTRAINT fk_submission_student FOREIGN KEY (student_membership_id, class_id)
        REFERENCES class_memberships (id, class_id) ON DELETE RESTRICT,
    INDEX ix_submission_student_updated (student_membership_id, updated_at, id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE submission_versions (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    submission_id BIGINT UNSIGNED NOT NULL,
    version_number INT NOT NULL,
    request_key VARCHAR(64) NOT NULL,
    request_payload JSON NOT NULL,
    summary TEXT NOT NULL,
    practice_snapshot JSON NULL,
    repository_url VARCHAR(1024) NULL,
    repository_ref VARCHAR(100) NULL,
    source_project_id BIGINT UNSIGNED NULL,
    source_project_title VARCHAR(120) NULL,
    status VARCHAR(16) NOT NULL,
    submitted_at DATETIME(6) NOT NULL,
    reviewed_at DATETIME(6) NULL,
    revision INT NOT NULL DEFAULT 1,
    CONSTRAINT pk_submission_versions PRIMARY KEY (id),
    CONSTRAINT uq_submission_version UNIQUE (submission_id, version_number),
    CONSTRAINT uq_submission_request UNIQUE (submission_id, request_key),
    CONSTRAINT fk_submission_versions_submission_id_submissions FOREIGN KEY (submission_id)
        REFERENCES submissions (id) ON DELETE RESTRICT,
    CONSTRAINT fk_submission_versions_source_project_id_projects FOREIGN KEY (source_project_id)
        REFERENCES projects (id) ON DELETE SET NULL,
    CONSTRAINT ck_submission_versions_positive_version CHECK (version_number >= 1),
    CONSTRAINT ck_submission_versions_submission_status CHECK (
        status IN ('submitted', 'returned', 'accepted')
    ),
    INDEX ix_submission_version_status_time (status, submitted_at, id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

ALTER TABLE submissions
    ADD CONSTRAINT fk_submission_latest FOREIGN KEY (id, latest_version_number)
        REFERENCES submission_versions (submission_id, version_number) ON DELETE RESTRICT;

CREATE TABLE judge_runs (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    submission_version_id BIGINT UNSIGNED NOT NULL,
    request_key VARCHAR(64) COLLATE utf8mb4_bin NOT NULL,
    template_id VARCHAR(64) NOT NULL,
    template_version VARCHAR(32) NOT NULL,
    language VARCHAR(16) NOT NULL,
    test_set_version VARCHAR(32) NOT NULL,
    status VARCHAR(16) NOT NULL,
    result VARCHAR(16) NULL,
    elapsed_ms INT UNSIGNED NULL,
    completed_at DATETIME(6) NULL,
    queued_at DATETIME(6) NULL,
    started_at DATETIME(6) NULL,
    compile_ms INT UNSIGNED NULL,
    exit_type VARCHAR(24) NULL,
    report JSON NULL,
    claim_count INT UNSIGNED NOT NULL DEFAULT 0,
    CONSTRAINT pk_judge_runs PRIMARY KEY (id),
    CONSTRAINT uq_judge_run_request UNIQUE (submission_version_id, request_key),
    CONSTRAINT fk_judge_runs_submission_version_id_submission_versions FOREIGN KEY (submission_version_id)
        REFERENCES submission_versions (id) ON DELETE RESTRICT,
    CONSTRAINT ck_judge_runs_language CHECK (language IN ('python','java')),
    CONSTRAINT ck_judge_runs_outcome CHECK (
        (status IN ('pending','running') AND result IS NULL AND elapsed_ms IS NULL AND completed_at IS NULL) OR
        (status = 'failed' AND result IS NULL AND elapsed_ms IS NOT NULL AND completed_at IS NOT NULL) OR
        (status = 'completed' AND result IS NOT NULL AND result IN ('passed','failed')
            AND elapsed_ms IS NOT NULL AND completed_at IS NOT NULL)
    ),
    INDEX ix_judge_queue (status, id),
    INDEX ix_judge_run_cutoff (submission_version_id, status, completed_at, id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE judge_case_results (
    run_id BIGINT UNSIGNED NOT NULL,
    test_id VARCHAR(32) NOT NULL,
    result VARCHAR(24) NOT NULL,
    elapsed_ms INT UNSIGNED NOT NULL,
    CONSTRAINT pk_judge_case_results PRIMARY KEY (run_id, test_id),
    CONSTRAINT fk_judge_case_results_run_id_judge_runs FOREIGN KEY (run_id)
        REFERENCES judge_runs (id) ON DELETE RESTRICT,
    CONSTRAINT ck_judge_case_results_result CHECK (
        result IN ('passed','wrong_answer','timeout','runtime_error','compile_error','resource_limit')
    )
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE class_review_batches (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    class_id BIGINT UNSIGNED NOT NULL,
    job_id VARCHAR(64) NOT NULL UNIQUE,
    source_cutoff DATETIME(6) NOT NULL,
    metrics JSON NOT NULL,
    CONSTRAINT fk_review_batch_class FOREIGN KEY (class_id) REFERENCES teaching_classes(id),
    INDEX ix_review_batch_cutoff (class_id, source_cutoff, id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE feedback (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    submission_id BIGINT UNSIGNED NOT NULL,
    version_number INT NOT NULL,
    class_id BIGINT UNSIGNED NOT NULL,
    teacher_membership_id BIGINT UNSIGNED NOT NULL,
    decision VARCHAR(16) NOT NULL,
    comment TEXT NOT NULL,
    issues JSON NULL,
    created_at DATETIME(6) NOT NULL,
    learning_record_id BIGINT UNSIGNED NULL,
    CONSTRAINT pk_feedback PRIMARY KEY (id),
    CONSTRAINT uq_feedback_version UNIQUE (submission_id, version_number),
    CONSTRAINT uq_feedback_learning_record_id UNIQUE (learning_record_id),
    CONSTRAINT fk_feedback_version FOREIGN KEY (submission_id, version_number)
        REFERENCES submission_versions (submission_id, version_number) ON DELETE RESTRICT,
    CONSTRAINT fk_feedback_class FOREIGN KEY (submission_id, class_id)
        REFERENCES submissions (id, class_id) ON DELETE RESTRICT,
    CONSTRAINT fk_feedback_teacher FOREIGN KEY (teacher_membership_id, class_id)
        REFERENCES class_memberships (id, class_id) ON DELETE RESTRICT,
    CONSTRAINT fk_feedback_learning_record_id_learning_records FOREIGN KEY (learning_record_id)
        REFERENCES learning_records (id) ON DELETE SET NULL,
    CONSTRAINT ck_feedback_feedback_decision CHECK (decision IN ('accept', 'return')),
    INDEX ix_feedback_teacher_created (teacher_membership_id, created_at, id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE notifications (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    recipient_user_id BIGINT UNSIGNED NOT NULL,
    event_key VARCHAR(160) NOT NULL,
    kind VARCHAR(32) NOT NULL,
    assignment_id BIGINT UNSIGNED NULL,
    feedback_id BIGINT UNSIGNED NULL,
    community_publication_id BIGINT UNSIGNED NULL,
    community_case_id BIGINT UNSIGNED NULL,
    created_at DATETIME(6) NOT NULL,
    read_at DATETIME(6) NULL,
    CONSTRAINT pk_notifications PRIMARY KEY (id),
    CONSTRAINT uq_notification_event UNIQUE (recipient_user_id, event_key),
    CONSTRAINT fk_notifications_recipient_user_id_users FOREIGN KEY (recipient_user_id)
        REFERENCES users (id) ON DELETE RESTRICT,
    CONSTRAINT fk_notifications_assignment_id_teaching_assignments FOREIGN KEY (assignment_id)
        REFERENCES teaching_assignments (id) ON DELETE RESTRICT,
    CONSTRAINT fk_notifications_feedback_id_feedback FOREIGN KEY (feedback_id)
        REFERENCES feedback (id) ON DELETE RESTRICT,
    CONSTRAINT fk_notification_publication FOREIGN KEY (community_publication_id)
        REFERENCES community_publications (id) ON DELETE RESTRICT,
    CONSTRAINT fk_notification_governance_case FOREIGN KEY (community_case_id)
        REFERENCES community_governance_cases (id) ON DELETE RESTRICT,
    CONSTRAINT ck_notifications_notification_kind CHECK (
        kind IN (
            'assignment_published', 'feedback_created',
            'community_publication_changed', 'community_case_resolved'
        )
    ),
    CONSTRAINT ck_notifications_notification_target CHECK (
        (kind = 'assignment_published' AND assignment_id IS NOT NULL
            AND feedback_id IS NULL AND community_publication_id IS NULL
            AND community_case_id IS NULL)
        OR (kind = 'feedback_created' AND assignment_id IS NOT NULL
            AND feedback_id IS NOT NULL AND community_publication_id IS NULL
            AND community_case_id IS NULL)
        OR (kind = 'community_publication_changed' AND assignment_id IS NULL
            AND feedback_id IS NULL AND community_publication_id IS NOT NULL
            AND community_case_id IS NULL)
        OR (kind = 'community_case_resolved' AND assignment_id IS NULL
            AND feedback_id IS NULL AND community_publication_id IS NULL
            AND community_case_id IS NOT NULL)
    ),
    INDEX ix_notification_recipient_read_created (
        recipient_user_id, read_at, created_at, id
    )
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;


-- S05 offline analytics
CREATE TABLE analytics_batches (
	batch_id CHAR(36) NOT NULL,
	owner_user_id BIGINT UNSIGNED NOT NULL,
	period_start DATE NOT NULL,
	period_end DATE NOT NULL,
	business_timezone VARCHAR(40) NOT NULL,
	source_cutoff DATETIME(6) NOT NULL,
	schema_version VARCHAR(64) NOT NULL,
	metric_version VARCHAR(64) NOT NULL,
	rule_version VARCHAR(64) NOT NULL,
	dataset_kind VARCHAR(16) NOT NULL,
	state VARCHAR(16) NOT NULL,
	input_counts JSON NOT NULL,
	quality JSON NOT NULL,
	topic_summary JSON NOT NULL,
	artifact_ref VARCHAR(255) COLLATE utf8mb4_bin NOT NULL,
	created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
	published_at DATETIME(6),
	CONSTRAINT pk_analytics_batches PRIMARY KEY (batch_id),
	CONSTRAINT ck_analytics_batches_valid_period CHECK (period_end >= period_start),
	CONSTRAINT ck_analytics_batches_publishable_kind CHECK (dataset_kind IN ('business','controlled')),
	CONSTRAINT ck_analytics_batches_valid_state CHECK (state IN ('prepared','failed','completed')),
	CONSTRAINT uq_analytics_source_identity UNIQUE (owner_user_id, artifact_ref, metric_version, rule_version),
	CONSTRAINT fk_analytics_batches_owner_user_id_users FOREIGN KEY(owner_user_id) REFERENCES users (id) ON DELETE RESTRICT
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_0900_ai_ci;

CREATE INDEX ix_analytics_owner_state_cutoff ON analytics_batches (owner_user_id, state, source_cutoff, batch_id);

CREATE TABLE analytics_daily_metrics (
	batch_id CHAR(36) NOT NULL,
	metric_date DATE NOT NULL,
	records BIGINT UNSIGNED NOT NULL,
	known_minutes BIGINT UNSIGNED NOT NULL,
	known_duration_count BIGINT UNSIGNED NOT NULL,
	missing_duration_count BIGINT UNSIGNED NOT NULL,
	known_zero_count BIGINT UNSIGNED NOT NULL,
	ordinary_count BIGINT UNSIGNED NOT NULL,
	trusted_teaching_count BIGINT UNSIGNED NOT NULL,
	unverified_claim_count BIGINT UNSIGNED NOT NULL,
	task_total BIGINT UNSIGNED NOT NULL,
	completed BIGINT UNSIGNED NOT NULL,
	cancelled BIGINT UNSIGNED NOT NULL,
	overdue_unfinished BIGINT UNSIGNED NOT NULL,
	cohort_count BIGINT UNSIGNED NOT NULL,
	revised_count BIGINT UNSIGNED NOT NULL,
	confirmed_count BIGINT UNSIGNED NOT NULL,
	CONSTRAINT pk_analytics_daily_metrics PRIMARY KEY (batch_id, metric_date),
	CONSTRAINT ck_analytics_daily_metrics_task_counts_valid CHECK (completed <= task_total AND cancelled <= task_total),
	CONSTRAINT ck_analytics_daily_metrics_record_coverage_valid CHECK (known_duration_count + missing_duration_count = records),
	CONSTRAINT ck_analytics_daily_metrics_source_counts_valid CHECK (ordinary_count + trusted_teaching_count + unverified_claim_count = records),
	CONSTRAINT fk_analytics_daily_metrics_batch_id_analytics_batches FOREIGN KEY(batch_id) REFERENCES analytics_batches (batch_id) ON DELETE RESTRICT
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_0900_ai_ci;


-- S07: approved fixed-template practice tables only.

CREATE TABLE practice_sessions (
	id CHAR(36) NOT NULL,
	owner_user_id BIGINT UNSIGNED NOT NULL,
	project_id BIGINT UNSIGNED NOT NULL,
	template_id VARCHAR(64) NOT NULL,
	template_version VARCHAR(32) NOT NULL,
	context_version INTEGER UNSIGNED NOT NULL,
	context_snapshot JSON NOT NULL,
	current_step_key VARCHAR(32) NOT NULL DEFAULT 'understand',
	status VARCHAR(32) NOT NULL DEFAULT 'ready',
	revision INTEGER UNSIGNED NOT NULL DEFAULT 1,
	active_operation_id CHAR(36),
	active_action VARCHAR(32),
	active_ai_request_id BIGINT UNSIGNED,
	step_outputs JSON NOT NULL,
	created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
	updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
	CONSTRAINT pk_practice_sessions PRIMARY KEY (id),
	CONSTRAINT ck_practice_sessions_context_version_positive CHECK (context_version >= 1),
	CONSTRAINT ck_practice_sessions_revision_positive CHECK (revision >= 1),
	CONSTRAINT ck_practice_sessions_valid_step CHECK (current_step_key IN ('understand','implement')),
	CONSTRAINT fk_practice_sessions_owner_user_id_users FOREIGN KEY(owner_user_id) REFERENCES users (id) ON DELETE RESTRICT,
	CONSTRAINT fk_practice_sessions_project_id_projects FOREIGN KEY(project_id) REFERENCES projects (id) ON DELETE CASCADE,
	CONSTRAINT ck_practice_sessions_practice_session_status CHECK (status IN ('ready', 'running', 'waiting_submission', 'waiting_revision', 'waiting_confirmation', 'failed', 'cancelled', 'completed')),
	CONSTRAINT fk_practice_sessions_active_ai_request_id_ai_requests FOREIGN KEY(active_ai_request_id) REFERENCES ai_requests (id) ON DELETE SET NULL
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_0900_ai_ci;

CREATE INDEX ix_practice_sessions_owner_created ON practice_sessions (owner_user_id, created_at, id);

CREATE INDEX ix_practice_sessions_project_status ON practice_sessions (project_id, status);

CREATE TABLE practice_attempts (
	id CHAR(36) NOT NULL,
	session_id CHAR(36) NOT NULL,
	step_key VARCHAR(32) NOT NULL,
	attempt_no INTEGER UNSIGNED NOT NULL,
	request_key VARCHAR(64) COLLATE utf8mb4_bin NOT NULL,
	code_text TEXT NOT NULL,
	declared_output JSON NOT NULL,
	self_statement BOOLEAN,
	status VARCHAR(32) NOT NULL DEFAULT 'submitted',
	operation_id CHAR(36),
	ai_request_id BIGINT UNSIGNED,
	review_schema_version VARCHAR(64),
	feedback JSON,
	reviewed_at DATETIME(6),
	created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
	updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
	CONSTRAINT pk_practice_attempts PRIMARY KEY (id),
	CONSTRAINT uq_practice_attempt_step_no UNIQUE (session_id, step_key, attempt_no),
	CONSTRAINT uq_practice_attempt_request UNIQUE (session_id, request_key),
	CONSTRAINT uq_practice_attempt_session_id UNIQUE (session_id, id),
	CONSTRAINT ck_practice_attempts_attempt_no_positive CHECK (attempt_no >= 1),
	CONSTRAINT ck_practice_attempts_submission_step CHECK (step_key = 'implement'),
	CONSTRAINT ck_practice_attempts_code_length CHECK (CHAR_LENGTH(code_text) <= 12000),
	CONSTRAINT fk_practice_attempts_session_id_practice_sessions FOREIGN KEY(session_id) REFERENCES practice_sessions (id) ON DELETE CASCADE,
	CONSTRAINT fk_practice_attempts_ai_request_id_ai_requests FOREIGN KEY(ai_request_id) REFERENCES ai_requests (id) ON DELETE SET NULL
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_0900_ai_ci;

CREATE TABLE practice_events (
	id CHAR(36) NOT NULL,
	session_id CHAR(36) NOT NULL,
	attempt_id CHAR(36),
	event_key VARCHAR(160) COLLATE utf8mb4_bin NOT NULL,
	event_type VARCHAR(48) NOT NULL,
	criterion_id VARCHAR(8),
	issue_type VARCHAR(64),
	confirmation_kind VARCHAR(32),
	occurred_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
	action_payload JSON NOT NULL,
	CONSTRAINT pk_practice_events PRIMARY KEY (id),
	CONSTRAINT fk_practice_events_attempt_session FOREIGN KEY(session_id, attempt_id) REFERENCES practice_attempts (session_id, id) ON DELETE CASCADE,
	CONSTRAINT uq_practice_event_key UNIQUE (session_id, event_key),
	CONSTRAINT ck_practice_events_valid_criterion CHECK (criterion_id IS NULL OR criterion_id IN ('C01','C02','C03','C04','C05','C06')),
	CONSTRAINT fk_practice_events_session_id_practice_sessions FOREIGN KEY(session_id) REFERENCES practice_sessions (id) ON DELETE CASCADE
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_0900_ai_ci;

CREATE INDEX ix_practice_events_session_time ON practice_events (session_id, occurred_at, id);

-- S10: approved recommendation-to-task mapping only.
CREATE TABLE practice_recommendation_applications (
	id CHAR(36) NOT NULL,
	owner_user_id BIGINT UNSIGNED NOT NULL,
	batch_id CHAR(36) NOT NULL,
	candidate_key VARCHAR(255) COLLATE utf8mb4_bin NOT NULL,
	request_key VARCHAR(64) COLLATE utf8mb4_bin NOT NULL,
	request_payload JSON NOT NULL,
	task_id BIGINT UNSIGNED NOT NULL,
	created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
	CONSTRAINT pk_practice_recommendation_applications PRIMARY KEY (id),
	CONSTRAINT uq_practice_application_candidate UNIQUE (owner_user_id, batch_id, candidate_key),
	CONSTRAINT uq_practice_application_request UNIQUE (owner_user_id, request_key),
	CONSTRAINT fk_practice_recommendation_applications_owner_user_id_users FOREIGN KEY(owner_user_id) REFERENCES users (id) ON DELETE RESTRICT,
	CONSTRAINT fk_practice_recommendation_applications_batch_id_analyti_3c13 FOREIGN KEY(batch_id) REFERENCES analytics_batches (batch_id) ON DELETE RESTRICT,
	CONSTRAINT fk_practice_recommendation_applications_task_id_daily_tasks FOREIGN KEY(task_id) REFERENCES daily_tasks (id) ON DELETE RESTRICT
)ENGINE=InnoDB CHARSET=utf8mb4 COLLATE utf8mb4_0900_ai_ci;
