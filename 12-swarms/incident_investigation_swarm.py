"""Demonstrate dynamic handoffs in a production debugging swarm."""

from threading import Lock

from strands import Agent, tool
from strands.models import BedrockModel
from strands.handlers.callback_handler import PrintingCallbackHandler
from strands.hooks import (
    AfterInvocationEvent,
    BeforeModelCallEvent,
    HookProvider,
    HookRegistry,
)

from strands.multiagent import Swarm
from strands.multiagent.base import Status

# ---------------------------------------------------------
# 1. MODEL CONFIGURATION
# ---------------------------------------------------------

model = BedrockModel(
    model_id="us.amazon.nova-micro-v1:0",
    region_name="us-east-1",
    max_tokens=1024,
)


# ---------------------------------------------------------
# 2. EXECUTION LIMITS AND OBSERVABILITY
# ---------------------------------------------------------


class ExecutionControls(HookProvider):
    """Enforces per-agent and global model call limits and collects execution metrics for observability and cost monitoring.

    a custom hook provider for cost control and observability.
    Before each model invocation (BeforeModelCallEvent), it checks whether the agent has reached its limit of 8 model calls or
    whether all agents combined have reached 24 model calls.
    If either limit is reached, it raises an exception to prevent further inference.
    After each agent invocation (AfterInvocationEvent), it prints the stop reason and accumulated token usage.

    Architecturally, it is a cross-cutting concern, similar to an interceptor in Spring Boot:
    it enforces execution policies and collects metrics without interfering with the agents' business responsibilities.
    It limits agent-loop model calls, but does not guarantee a hard financial ceiling covering provider-level retries.
    """

    def __init__(self) -> None:
        self.calls_count = {}
        self.lock = Lock()

    def register_hooks(self, registry: HookRegistry) -> None:
        registry.add_callback(BeforeModelCallEvent, self.limit_model_calls)
        registry.add_callback(AfterInvocationEvent, self.log_metrics)

    def limit_model_calls(self, event: BeforeModelCallEvent) -> None:
        agent_name = event.agent.name

        # Count across all invocations, including revisits and nested agents.
        with self.lock:
            count = self.calls_count.get(agent_name, 0)
            if count >= 8 or sum(self.calls_count.values()) >= 24:
                raise RuntimeError(f"Model-call budget reached: {agent_name}")
            self.calls_count[agent_name] = count + 1

        print(f"[{agent_name}] Model call: {count + 1}")

    def log_metrics(self, event: AfterInvocationEvent) -> None:
        result = event.result
        if result is not None:
            print(f"[{event.agent.name}] Stop reason: {result.stop_reason}")
            print(
                f"[{event.agent.name}] Usage (accumulated): "
                f"{result.metrics.accumulated_usage}"
            )


execution_controls = ExecutionControls()


# ---------------------------------------------------------
# 3. MOCK TOOLS
# ---------------------------------------------------------


@tool
def check_application_logs(service_name: str, time_range: str = "last_hour") -> str:
    """Search application logs for errors and anomalies.

    Args:
        service_name: Name of the service to check logs for
        time_range: Time range to search (e.g., "last_hour", "last_24h")
    """
    return f"""[Log Analysis for {service_name} - {time_range}]
- 14:32:01 ERROR PaymentService: Connection timeout to database (5 occurrences)
- 14:32:15 ERROR PaymentService: Failed to process transaction tx-8891 - DBConnectionError
- 14:33:02 WARN PaymentService: Retry attempt 3/3 failed for db connection pool
- 14:33:45 ERROR PaymentService: Circuit breaker OPEN for database connections
- 14:34:00 INFO PaymentService: Fallback response returned for 12 requests"""


@tool
def check_metrics_dashboard(service_name: str, metric_type: str = "all") -> str:
    """Pull metrics from the monitoring dashboard.

    Args:
        service_name: Name of the service to check metrics for
        metric_type: Type of metrics - "latency", "errors", "throughput", or "all"
    """
    return f"""[Metrics Dashboard for {service_name}]
- Error rate: 23% (baseline: 0.1%) — spike started at 14:31 UTC
- P99 latency: 12,400ms (baseline: 180ms)
- Database connection pool: 0 available / 50 max (exhausted)
- CPU: 34% (normal)
- Memory: 61% (normal)
- Active DB connections: 50/50 (saturated since 14:31)"""


@tool
def check_recent_deployments(time_range: str = "last_24h") -> str:
    """Check recent deployments and infrastructure changes.

    Args:
        time_range: Time range to search for deployments
    """
    return f"""[Recent Deployments - {time_range}]
- 14:28 UTC: payment-service v2.4.1 deployed (changed: connection pool config)
  Commit: "Reduce max idle connections from 20 to 5 for cost optimization"
  Author: dev-team-3
- 12:00 UTC: monitoring-agent v1.2.0 deployed (no service impact)
- Yesterday 09:00 UTC: auth-service v3.1.0 deployed (unrelated)"""


@tool
def check_infrastructure_status(component: str = "all") -> str:
    """Check infrastructure health for databases, networks, and compute.

    Args:
        component: Specific component to check - "database", "network", "compute", or "all"
    """
    return f"""[Infrastructure Status - {component}]
- RDS Primary (payment-db): Status AVAILABLE, connections 50/50 (MAX)
- RDS Read Replica: Status AVAILABLE, connections 12/50
- Network: No packet loss, latency normal
- Load Balancer: Healthy, no 5xx from LB itself
- Note: Connection limit on payment-db was not changed. Pool exhaustion is client-side."""


# ---------------------------------------------------------
# 4. SPECIALIZED AGENTS
#
# # | Prompt component    | Question to answer
#   |---------------------|-------------------------------------
# 1 | Persona             | Who am I?
# 2 | Responsibility      | What should I accomplish?
# 3 | Tool selection      | Which tools should I use and when?
# 4 | Decision criteria   | How should I evaluate my findings?
# 5 | Handoff criteria    | When and to whom do I transfer control?
# 6 | Completion criteria | When is my task finished?
# ---------------------------------------------------------

incident_router_agent = Agent(
    name="incident_router",
    model=model,
    # limits model calls to prevent uncontrolled execution and costs.
    # collects 1. stop reasons and 2. token usage for observability.
    hooks=[execution_controls],
    # streams agent responses to the console in real time.
    # `verbose_tool_use=True`, it also displays tool invocations and their details for execution visibility.
    callback_handler=PrintingCallbackHandler(verbose_tool_use=True),
    system_prompt="""You are the incident router agent. When a production issue is reported,
    do an initial assessment and hand off to the most relevant specialist.
    If it sounds like an application error, hand off to log_analyst.
    If it sounds like a performance or capacity issue, hand off to metrics_analyst.
    If it sounds like a deployment or infrastructure issue, hand off to deployment_reviewer.

    Before handing off, briefly state your assessment of the incident.
    State which agent you selected and why.
    Keep each explanation to one sentence.""",
)

log_analyst_agent = Agent(
    name="log_analyst",
    model=model,
    hooks=[execution_controls],
    callback_handler=PrintingCallbackHandler(verbose_tool_use=True),
    system_prompt="""You analyze application logs to identify root causes.
    Use the check_application_logs tool to investigate.
    If you find evidence pointing to infrastructure or deployment issues, hand off to the relevant specialist.
    If you find the root cause, provide a clear summary and resolution recommendation.

    Before calling a tool, briefly state what you are investigating.
    After receiving a tool result, briefly summarize your findings.
    Before handing off, state which agent you selected and why.
    Keep each explanation to one sentence.""",
    tools=[check_application_logs],
)

metrics_analyst_agent = Agent(
    name="metrics_analyst",
    model=model,
    hooks=[execution_controls],
    callback_handler=PrintingCallbackHandler(verbose_tool_use=True),
    system_prompt="""You analyze system metrics and dashboards to identify performance issues.
    Use the check_metrics_dashboard tool to investigate.
    If metrics point to a recent change causing the issue, hand off to deployment_reviewer.
    If metrics point to application-level errors, hand off to log_analyst.
    If you identify the root cause, provide a clear summary.

    Before calling a tool, briefly state what you are investigating.
    After receiving a tool result, briefly summarize your findings.
    Before handing off, state which agent you selected and why.
    Keep each explanation to one sentence.""",
    tools=[check_metrics_dashboard],
)

deployment_reviewer_agent = Agent(
    name="deployment_reviewer",
    model=model,
    hooks=[execution_controls],
    callback_handler=PrintingCallbackHandler(verbose_tool_use=True),
    system_prompt="""You review recent deployments and infrastructure changes to find what caused an incident.
    Use check_recent_deployments and check_infrastructure_status to investigate.

    If the evidence identifies a likely cause:
    - Describe the likely cause.
    - Identify the relevant deployment.
    - Recommend a resolution or rollback.
    - Return your final findings and end the investigation.
    - Do not hand off to another agent.

    Only hand off to another specialist if essential information is missing.
    Do not hand off for confirmation of findings already supported by the evidence.

    Before calling a tool, briefly state what you are investigating.
    After receiving a tool result, briefly summarize your findings.
    Before handing off, state which agent you selected and why.
    Keep each explanation to one sentence.""",
    tools=[check_recent_deployments, check_infrastructure_status],
)
# ---------------------------------------------------------
# 5. SWARM ORCHESTRATION
# ---------------------------------------------------------


def swarm_orchestrator(task: str) -> str:
    """Execute the debugging swarm and return the final findings."""

    # The active agent chooses when and to whom to hand off.
    incident_investigation_swarm = Swarm(
        [
            incident_router_agent,
            log_analyst_agent,
            metrics_analyst_agent,
            deployment_reviewer_agent,
        ],
        entry_point=incident_router_agent,
        max_handoffs=7,
        max_iterations=8,
        execution_timeout=180.0,
        node_timeout=90.0,
        repetitive_handoff_detection_window=4,
        repetitive_handoff_min_unique_agents=3,
    )

    result = incident_investigation_swarm(task)

    print(f"\n[SWARM] Status: {result.status}")
    print(f"[SWARM] Path: {' → '.join(n.node_id for n in result.node_history)}")
    print(f"[SWARM] Usage: {result.accumulated_usage}")
    print(f"[SWARM] Model calls: {execution_controls.calls_count}")

    if result.status != Status.COMPLETED:
        raise RuntimeError(f"Swarm execution failed: {result.status}")

    final_node_id = result.node_history[-1].node_id
    return str(result.results[final_node_id].result)


# ---------------------------------------------------------
# 6. MAIN FUNCTION
# ---------------------------------------------------------


def main() -> None:
    incident_description = (
        "The payment service is returning HTTP 500 errors for about 25% of requests. "
        "The issue started around 30 minutes ago."
    )
    print(f"\n[SWARM] Starting debugging swarm for task: {incident_description }")
    result = swarm_orchestrator(incident_description)

    print("\n[SWARM] Final findings:")
    print(result)


if __name__ == "__main__":
    main()
