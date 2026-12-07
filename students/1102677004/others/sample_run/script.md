# Presentation Script

Total: 1108 words (about 8.5 min at 130 wpm)

## Slide 1. A Survey on LLM-based Multi-Agent Systems
*83 words · about 38 sec*

Good day, everyone. Today, I am presenting our survey titled 'A Survey on LLM-based Multi-Agent System: Recent Advances and New Frontiers in Application,' authored by Shuaihang Chen, Yuanxing Liu, Wei Han, Weinan Zhang, and Ting Liu. Over the past two years, large language models have fundamentally reshaped autonomous systems. In this talk, I will walk you through a comprehensive review of LLM-based multi-agent systems, detailing our application-oriented taxonomy across task-solving, simulation, and agent evaluation, while highlighting key architectural designs and open research challenges.

## Slide 2. Emergence of LLM-Based Multi-Agent Systems
*125 words · about 58 sec*

Let us begin with the emergence and motivation behind LLM-based multi-agent systems, or LLM-MAS. Traditional reinforcement learning agents often encounter severe capability constraints when confronted with high-dimensional, complex decision-making spaces. Generative agents, driven by foundation large language models as their core reasoning controllers, overcome these limitations through rich natural language understanding, generalized reasoning, and contextual planning. To capture the state of this rapidly expanding field, our survey synthesizes one hundred and twenty-five papers published across premier venues such as ACL, NeurIPS, AAAI, and ICLR in 2023 and 2024, alongside influential arXiv preprints. Unlike previous surveys that focus narrowly on generic agent workflows, we introduce an updated taxonomy categorized directly by functional operational goals, while systematically cataloging open-source frameworks, domain-specific evaluation benchmarks, and underlying systemic constraints.

## Slide 3. Overview of LLM-MAS Architecture
*116 words · about 54 sec*

This brings us to the overall architectural schematic of LLM-MAS, illustrated here on slide three. At its foundation, an LLM-MAS orchestrates three tightly linked tiers: foundation large language models that supply general intelligence, autonomous generative agents characterized by distinct profiles and capabilities, and structured environment layers that facilitate physical or digital execution. Our survey distinctly separates prior foundational concepts from our novel application-driven taxonomy. As visualized in the architecture, inter-agent workflows diverge into three primary operational paradigms: collaborative problem solving to complete complex tasks, behavioral simulation within customized social or physical sandboxes, and competitive or cooperative arenas designed specifically for generative agent evaluation and training. Let us now examine the internal anatomy of these generative agents.

## Slide 4. Core Characteristics of Generative Agents
*116 words · about 54 sec*

Generative agents in multi-agent environments are structured around four core functional pillars. First, role profiling establishes agent personas, specific domain knowledge, and behavioral guidelines, ensuring diverse viewpoints and division of labor across collective settings. Second, agents rely on a three-tiered memory architecture: sensory memory captures immediate environment observations, short-term conversational buffers maintain immediate interaction flow, and long-term memory stores synthesized experiences for future retrieval. Third, behavioral planning empowers agents to decompose complex, long-horizon objectives into manageable tactical sub-tasks, adapting dynamically to intermediate milestones. Finally, action execution translates these internal reasoning paths into concrete interventions, invoking structured API tools, generating executable code, or dispatching external actions. Together, these mechanisms enable agents to operate autonomously over extended horizons.

## Slide 5. Environment Dynamics and Communication Interfaces
*112 words · about 52 sec*

Of course, agents do not operate in a vacuum; they function within structured environments and communicate with one another. The environment consists of three vital components: execution tools, environmental rules, and intervention interfaces. Tools transform agent text instructions into executable system calls. Rules enforce operational constraints, social norms, and communication protocols governing multi-agent interactions. Intervention interfaces allow human supervisors or automated safety monitors to track progress, steer trajectories, or halt execution when anomalies occur. Turning to communication, agents exchange information to achieve alignment, consensus, or cooperation. This communication can proceed via rich, interpretable natural language dialogues or through structured, compact custom signals that are readily differentiable and suitable for multi-agent policy-gradient training.

## Slide 6. Application Domain: Solving Complex Tasks
*120 words · about 55 sec*

With the structural components established, we explore our first major application domain: solving complex tasks. Here, multi-agent systems organize reasoning into multi-stage serial pipelines, collective decision-making via multi-agent debate and voting schemes, and self-refine reflection loops where specialized critic agents critique and iterate on solutions. However, multi-agent coordination introduces significant communication overhead and combinatorial explosion. To mitigate this, recent work incorporates speed optimizations such as non-verbal communication and distributed discussion topologies designed for information asymmetry. Several leading open-source frameworks operationalize these architectures, notably MetaGPT for software-oriented role workflows, AgentScope for distributed message passing, and OpenAI Swarm for lightweight agent orchestration. Benchmarking in this domain tracks domain execution metrics, tool invocation counts, QA accuracy, and TrueSkill ratings against runtime communication costs.

## Slide 7. Application Domain: Scenario Simulation
*124 words · about 57 sec*

The second major domain in our taxonomy is scenario simulation. Simulating complex phenomena using LLM-MAS provides virtual sandboxes that significantly reduce real-world experimentation costs and ethical hazards. Researchers have successfully scaled these virtual sandboxes up to one million interacting agents. In specialized domains, such as healthcare, simulation frameworks can train medical agents across thousands of synthetic patient interactions in merely a matter of days. In the social sphere, LLM-MAS enables researchers to model information cocoons, emotional contagion, urban dynamics within Urban Generative Intelligence frameworks, and strategic interactions in social deduction games like Werewolf and Avalon. In the physical domain, simulations model wireless communication networks and mobility patterns. Validating these simulations requires rigorous metrics assessing real-world behavioral consistency and time-series alignment of simulated information dissemination.

## Slide 8. Evaluating and Training Generative Agents
*106 words · about 49 sec*

The third key application domain is utilizing LLM-MAS to evaluate and train generative agents themselves. Traditional static evaluation fails to test dynamic adaptability; in response, multi-agent systems construct dynamic competitive and cooperative arenas that evaluate strategic planning, emergent leadership, competitive gaming prowess, and multimodal Theory of Mind capabilities. Beyond assessment, multi-agent interaction is an effective driver for agent learning. LLM-MAS systems automatically generate high-quality synthetic instruction data for supervised fine-tuning, and they establish environments for multi-agent reinforcement learning. Furthermore, multi-agent interaction offers a cost-effective paradigm for social alignment, helping circumvent vulnerabilities like reward hacking and optimization instability that frequently plague standard reinforcement learning from human feedback.

## Slide 9. Primary Challenges and Systemic Bottlenecks
*104 words · about 48 sec*

Despite these impressive advances, LLM-MAS research faces substantial systemic bottlenecks across three critical layers. First, at the single-agent level, deficiencies in base foundation models cause alignment failures when portraying diverse personas, frequent hallucinations during inter-agent dialogue, and degradation under limited long-context retention. Second, at the system interaction level, multi-agent environments suffer from an efficiency explosion caused by repeated autoregressive model querying at scale, alongside cascading error propagation where early individual mistakes compound uncontrollably across interaction rounds. Third, at the evaluation level, the community critically lacks objective, standardized population-level behavioral metrics and automated comparative benchmarks that can systematically evaluate distinct multi-agent architectures under standardized conditions.

## Slide 10. Conclusion and Future Research Directions
*102 words · about 47 sec*

In conclusion, LLM-based multi-agent systems represent a paradigm shift, transitioning artificial intelligence from solitary task execution toward collective intelligence. By structuring one hundred and twenty-five recent studies into a cohesive taxonomy spanning task solving, scenario simulation, and agent evaluation, our survey clarifies the core principles and shared infrastructure driving this frontier. Sustained progress will require tackling foundational challenges: establishing resilient communication protocols, mitigating accumulative errors across dialogue turns, and constructing standardized benchmark suites. We hope this survey serves as a solid foundation for researchers exploring the next generation of cooperative AI systems. Thank you for your time, and I welcome any questions.
