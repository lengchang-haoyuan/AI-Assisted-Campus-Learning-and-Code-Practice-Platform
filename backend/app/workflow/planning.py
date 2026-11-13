"""项目规划结果到 Context 候选的统一映射；生成与采纳共用。"""
from app.workflow.schemas import (
    WorkflowNodeResult, RequirementsAnalysisNodeResult, TechStackAnalysisNodeResult,
    ArchitectureDesignNodeResult, ExerciseHintNodeResult, CodeExplanationNodeResult, AnswerReviewNodeResult,
)

PLANNING_NODE_TYPES = frozenset({"requirements_analysis", "tech_stack_analysis", "architecture_design"})
PLANNING_MODE = "candidate-v1"

def planning_updates(result: WorkflowNodeResult) -> dict[str, object]:
    if isinstance(result, (ExerciseHintNodeResult, CodeExplanationNodeResult, AnswerReviewNodeResult)):
        # 教学输出由已有节点结果和运行记录保存，不改写项目需求与技术栈。
        return {}
    if isinstance(result, RequirementsAnalysisNodeResult):
        return {
            "requirements": [
                item.model_dump(mode="json") for item in result.requirements
            ],
            "features": list(result.features),
            "constraints": list(result.constraints),
        }
    if isinstance(result, TechStackAnalysisNodeResult):
        return {
            "language": result.language.value,
            "framework": result.framework.value,
            "frontend": result.frontend.value,
            "backend": result.backend.value,
            "database": result.database.value,
        }
    if isinstance(result, ArchitectureDesignNodeResult):
        return {
            "architecture": {
                "style": result.style,
                "components": [
                    component.model_dump(mode="json")
                    for component in result.components
                ],
                "data_flows": [
                    flow.model_dump(mode="json") for flow in result.data_flows
                ],
                "decisions": [
                    decision.model_dump(mode="json")
                    for decision in result.decisions
                ],
            }
        }
    raise TypeError("未知 Workflow 节点结果")

