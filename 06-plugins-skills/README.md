# Lesson 06 — Agent Plugins & Skills

##  What is a plugin?

A plugin is a reusable, self-contained package of functionality that extends an agent's behaviour. It bundles related hooks, tools, and initialization logic so that the entire package can be attached to any agent with a single declaration, rather than registering each component individually.

The closest analogies in other ecosystems are a Spring Boot starter or a Helm chart — both package related components into a deployable unit.

**Corrected definition:** A plugin is a *composition and reusability mechanism*, not an execution mechanism. It does not run anything itself; it registers things that run.

```mermaid
graph TD
     P[Plugin] --> H1[Authorization hook]
     P --> H2[Human approval hook]
     P --> H3[Audit logging hook]
     P --> V[Sensitive data validation]
     P --> T[Security tools]

    style P fill:#4a90d9,color:#fff
```

---

##  What is a skill?

A skill is a collection of task-specific natural-language instructions that teaches an agent *how to perform a particular type of work*. It does not give the agent a new capability — it gives the agent a procedure for using capabilities it already has.

**Validated component distinctions:**

```mermaid
graph LR
     subgraph Agent["Agent composition"]
         T["Tool<br/>Gives a capability"]
         S["Skill<br/>Teaches a procedure"]
         H["Hook<br/>Controls execution"]
         P["Plugin<br/>Packages reusable functionality"]
    end
```

The distinction between tool and skill is the most important one to hold clearly:

| **Component** | **Purpose**                     | **Example**              |
| ------------- | ------------------------------- | ------------------------ |
| **Tool**      | Gives the agent a capability    | `process_refund()`       |
| **Skill**     | Teaches the agent a procedure   | Refund policy steps      |
| **Hook**      | Controls agent execution        | Budget cap, cancellation |
| **Plugin**    | Packages reusable functionality | Security plugin          |

---

##  Progressive disclosure — context engineering

This is the central architectural concept of the chapter. The problem it solves is prompt bloat: loading every procedure into the system prompt regardless of relevance.

Skills solve this with progressive disclosure. The agent initially receives only lightweight metadata — names and descriptions of available skills. When it identifies a relevant skill, it loads the full instructions on demand.

```mermaid
sequenceDiagram
     participant User
     participant Agent
     participant SkillRegistry

     User->>Agent: "I need a refund for order #1234"
     Agent->>SkillRegistry: What skills are available?
     SkillRegistry-->>Agent: [account-troubleshooting, order-tracking, refund-processing, pdf-processing]
     Note over Agent: Identifies refund-processing as relevant
     Agent->>SkillRegistry: Load refund-processing/SKILL.md
     SkillRegistry-->>Agent: Full refund procedure instructions
    Agent->>Agent: Execute procedure with loaded context
```

This places skills alongside RAG and tool filtering as the three on-demand context engineering techniques:

```mermaid
graph TD
     P["Architectural principle:<br/>Provide relevant context<br/>on demand"]

     P --> R["RAG<br/>Relevant knowledge"]
     P --> TF["Tool filtering<br/>Relevant capabilities"]
     P --> SK["Skills<br/>Relevant instructions"]

    style P fill:#2d6a4f,color:#fff
```

**Knowledge, capabilities, and procedures** — three different things, one architectural principle.

---

##  The security distinction: skills guide, hooks enforce

This is a critical production architecture point. A skill can instruct the agent to require supervisor approval for refunds over $500. But natural-language instructions are not deterministic enforcement.

```mermaid
flowchart TD
     R["Refund request<br/>> $500"]

     subgraph Skill["Skill — guides behaviour"]
         SI["Instruction: require supervisor approval"]
     end

     subgraph Hook["Hook — enforces behaviour"]
         HI["event.cancel_tool = 'Supervisor approval required'"]
     end

     R --> Skill
     R --> Hook

     Skill -->|Model may or may not follow| O1[Outcome: uncertain]
     Hook -->|Deterministic cancellation| O2[Outcome: guaranteed]

     style O1 fill:#e63946,color:#fff
    style O2 fill:#2d6a4f,color:#fff
```

**Skills guide. Hooks enforce.** If the business rule must be guaranteed, it belongs in a hook or a backend authorization mechanism, not a skill.

An additional practical note: skills do not create missing tools. A skill that instructs the agent to send a password-reset email requires a tool that can actually send email. The skill describes the procedure; the tool provides the capability.

---

##  Goal Loop

Goal Loop is a built-in plugin that introduces a validation cycle after the agent produces its response. Instead of accepting the agent's self-reported completion, an external validator checks the actual outcome.

```mermaid
flowchart TD
     I[User invocation] --> AL[Agent loop]
     AL --> R[Agent response]
     R --> V{"Goal Loop<br/>validation"}

     V -->|Pass| F[Final response to user]
     V -->|Fail| FB[Failure details fed back to agent]
     FB --> AL

     V -->|Attempt limit reached| E["Return best effort<br/>with failure context"]

     style F fill:#2d6a4f,color:#fff
    style E fill:#e63946,color:#fff
```

Validation can be performed by deterministic code (unit tests, schema checks, rule evaluation) or by a second LLM acting as a judge. The retry loop must always be bounded by an attempt limit or a timeout — Goal Loop wraps the agent loop itself, so unbounded retries multiply inference costs directly.

---

##  Complete architectural vocabulary

```mermaid
graph TD
     subgraph Reasoning["Reasoning layer"]
         M["Model<br/>Reasoning and decision-making"]
     end

     subgraph Execution["Execution layer"]
         T["Tool<br/>Executing an action"]
         MCP["MCP<br/>Standardised tool integration"]
     end

     subgraph Control["Control layer"]
         CB["Callback<br/>Observing execution"]
         H["Hook<br/>Controlling execution"]
     end

     subgraph Composition["Composition layer"]
         PL["Plugin<br/>Packaging reusable behaviour"]
         SK["Skill<br/>Providing on-demand instructions"]
     end

     subgraph Verification["Verification layer"]
         GL["Goal Loop<br/>Verifying task completion"]
     end

     M --> T
     T --> MCP
     T --> CB
     CB --> H
     H --> PL
     PL --> SK
    SK --> GL
```

---

##  The two concepts worth retaining

**Progressive disclosure:** Do not give the agent every instruction upfront. Load relevant procedures when needed. This is the same principle as RAG and tool filtering, applied to instructions.

**Goal verification:** Do not trust the agent's self-reported completion. Verify the actual outcome independently, with a bounded retry limit.

Both are directly relevant to production AI architecture and GenAI Professional preparation.

##  Key Concepts

- Skills externalize task-specific instructions from the system prompt.
- Progressive disclosure is lazy loading applied to instructions.
- AgentSkills is a built-in Strands plugin.
- Skills are a context engineering and modularity pattern.

```mermaid
graph TD
    SD[skills/]

    SD --> A[account-troubleshooting/]
    SD --> O[order-tracking/]
    SD --> P[pdf-processing/]
    SD --> R[refund-processing/]

    A --> A1[SKILL.md\nname · description · instructions]
    O --> O1[SKILL.md\nname · description · instructions]
    P --> P1[SKILL.md\nname · description · instructions]
    R --> R1[SKILL.md\nname · description · instructions]

    style SD fill:#4a90d9,color:#fff
```

##  Skill Structure

Each skill has its own directory containing a SKILL.md file:

- YAML front matter: name and description.
- Markdown body: procedural instructions.
- Optional supporting resources.

Skills are instructions, not executable or deterministic workflows.

##  customer_service.py

- AgentSkills(skills=[...]): discover available skills.
- plugins=[skills_plugin]: register the plugin with the agent.
- The plugin automatically registers the skills tool.
- Custom tools provide executable business capabilities.
- The agent retains conversation history across requests.

##  Skill Activation Mechanism

1. AgentSkills discovers SKILL.md files.
2. YAML metadata is transformed into XML.
3. Skill metadata is injected into the system prompt.
4. The skills tool is registered automatically.
5. The LLM selects a skill when it considers it relevant.
6. The plugin retrieves the Markdown instructions.
7. Instructions enter conversation context through a toolResult.
8. The next inference receives the full instructions.

Skill activation uses ordinary tool calling.
No dedicated Bedrock skill API is involved.
```mermaid
sequenceDiagram
    participant Agent
    participant Plugin as AgentSkills Plugin
    participant LLM as Amazon Nova Micro
    participant CW as CloudWatch

    Agent->>Plugin: Discover SKILL.md files
    Plugin-->>Agent: YAML metadata → XML
    Agent->>LLM: Inference 1\nSystem prompt + skill metadata + skills tool schema
    LLM-->>Agent: Tool call: skills("account-troubleshooting")
    Agent->>Plugin: Retrieve full SKILL.md
    Plugin-->>Agent: Markdown instructions as toolResult
    Agent->>LLM: Inference 2\nFull instructions now in conversation context
    LLM-->>Agent: Final response
    Agent->>CW: Invocation logs written
```

##  CloudWatch Invocation Log Findings

Verified through six actual Bedrock ConverseStream invocation logs.

- Log 1: skill metadata and skills tool schema present.
- Logs 1–2: refund request without skill activation.
- Logs 3–4: order tracking without skill activation.
- Log 5: account-troubleshooting skill selected.
- Log 6: full Markdown instructions received as a toolResult.
- System prompt and tool configuration remained unchanged.
- Skill activation extended conversation context, not the system prompt.

##  Experimental Results

Request                 | Skill activated | Inferences
------------------------|-----------------|-----------
Refund processing       | No              | 2
Order tracking          | No              | 2
Account troubleshooting | Yes             | 2

- All four skill definitions were successfully discovered.
- Only one of the three requested workflows activated its skill.
- Refund eligibility verification was skipped.
- Order delay compensation instructions were not applied.
- Account troubleshooting instructions were successfully loaded.
- No actual refund or account modification was performed.

##  Token Consumption

Invocation | Input tokens | Output tokens
-----------|--------------|--------------
1          | 1089         | 84
2          | 1327         | 149
3          | 1502         | 129
4          | 1723         | 179
5          | 1921         | 158
6          | 2413         | 134
-----------|--------------|--------------
Total      | 9975         | 833

- Total consumption: 10,808 tokens.
- Input context increased by 492 tokens following skill activation.
- This increase includes skill content, assistant messages and tool metadata.
- No prompt-cache reads or writes occurred.
- Progressive disclosure does not prevent subsequent context accumulation.
- Cost savings against an eager-loading approach were not measured.
```mermaid
xychart-beta
    title "Input token growth across invocations"
    x-axis [1, 2, 3, 4, 5, 6]
    y-axis "Input tokens" 0 --> 2600
    bar [1089, 1327, 1502, 1723, 1921, 2413]
```

##  Architectural Benefits

- Separation of concerns.
- Instruction modularity and maintainability.
- Reusability across agents.
- Reduced upfront instruction context.
- Independent evolution of procedural knowledge and application code.
```mermaid
graph LR
    SK[Skills pattern]

    SK --> B1[Separation of concerns]
    SK --> B2[Instruction modularity\nand maintainability]
    SK --> B3[Reusability across agents]
    SK --> B4[Reduced upfront\ninstruction context]
    SK --> B5[Independent evolution of\nprocedural knowledge\nand application code]

    style SK fill:#4a90d9,color:#fff
```
##  Architectural Limitations

- Skill discovery does not guarantee skill activation.
- Skill activation does not guarantee instruction compliance.
- Skills cannot enforce mandatory business rules.
- Loaded instructions may remain in conversation history.
- Skill activation can introduce additional inference cycles.
- Skills do not provide authorization or session isolation.
- Model capability may affect skill selection reliability.
```mermaid
graph LR
    SK[Skills pattern]

    SK --> L1[Discovery does not\nguarantee activation]
    SK --> L2[Activation does not\nguarantee compliance]
    SK --> L3[Cannot enforce\nmandatory business rules]
    SK --> L4[Loaded instructions persist\nin conversation history]
    SK --> L5[May introduce additional\ninference cycles]
    SK --> L6[No authorization or\nsession isolation]
    SK --> L7[Model capability affects\nselection reliability]

    style SK fill:#e63946,color:#fff
```

##  Lessons Learned

Component              | Responsibility
-----------------------|---------------------------------
System prompt          | General behavioral guidance
Skills                 | Reusable procedural knowledge
Tools                  | Executable capabilities
Hooks                  | Deterministic policy enforcement
Interrupts             | Human approval gates
Deterministic workflow | Mandatory execution sequence

- Use skills for guidance, not enforcement.
- Enforce refund eligibility and authorization programmatically.
- Use interrupts for mandatory human approval.
- Isolate conversation history between customers.
- Register only relevant skills and executable capabilities.
- Validate agent behavior using actual inference logs.
- Distinguish framework capabilities from architectural guarantees.
```mermaid
graph TD
    subgraph Guidance["Guidance layer — probabilistic"]
        SP[System prompt\nGeneral behavioral guidance]
        SK[Skills\nReusable procedural knowledge]
    end

    subgraph Execution["Execution layer — deterministic"]
        T[Tools\nExecutable capabilities]
        H[Hooks\nDeterministic policy enforcement]
        INT[Interrupts\nHuman approval gates]
        DW[Deterministic workflow\nMandatory execution sequence]
    end

    style SP fill:#4a90d9,color:#fff
    style SK fill:#4a90d9,color:#fff
    style T fill:#2d6a4f,color:#fff
    style H fill:#2d6a4f,color:#fff
    style INT fill:#2d6a4f,color:#fff
    style DW fill:#2d6a4f,color:#fff

```

##  Conclusion

Skills are primarily a modularity and context optimization pattern,
not a reliability or security pattern.

We gained lazy loading, not deterministic execution.
```mermaid

flowchart LR
    A[Skills] -->|provide| B[Lazy loading\nof instructions]
    A -->|do not provide| C[Deterministic execution]

    B --> D[Modularity and\ncontext optimization]
    C --> E[Reliability and\nsecurity guarantees]

    style B fill:#2d6a4f,color:#fff
    style C fill:#e63946,color:#fff
    style D fill:#2d6a4f,color:#fff
    style E fill:#e63946,color:#fff
```

##  Lab Status

- Customer service agent: implemented and tested.
- Skill discovery: verified.
- Progressive disclosure: verified through CloudWatch.
- Architectural limitations: identified experimentally.
- GoalLoop: theory covered; hands-on testing deferred.
- Model: Amazon Nova Micro.