# NL2Dash — Natural Language to Unified Dashboards 🚀

Welcome to our official submission for **Hacklanta**! 

## 1. Elevator Pitch
**NL2Dash** is a unified agentic platform that seamlessly merges state-of-the-art Text-to-SQL conversion (BIRD-Bench) with automated data insights (PRISM). It actively converses with your data to not only answer complex natural language queries, but to instantly architect and generate production-ready, interactive React+D3 dashboards tailored exactly to specific leadership personas (CEO, CFO, CTO) in real time. 

## 2. About the Project

### What Inspired Us
The gap between data engineering and business intelligence is notoriously vast. Most companies sit on massive troves of SQL databases but rely on disjointed, manual pipelines to get that data into the hands of decision-makers. We were inspired by the friction experienced by executives who ask simple questions like *"What was our return on investment last quarter across product segments?"* and have to wait days for a Data Analyst to build a static report. We wanted to build an AI orchestrator that handles the entire pipeline: from language understanding, to SQL execution, to frontend React generation.

### What We Learned
We learned how complex multi-agent orchestration can be when combining deterministic execution (like SQL querying) with generative UI composition. Fine-tuning the LLM to output accurate, optimized SQL required a deep understanding of conditional probabilities. For instance, optimizing the decoding step of the Text-to-SQL model:
$$ P(Y_{SQL} | X_{text}) = \prod_{i=1}^{N} P(y_i | y_{<i}, X_{text}) $$
We also mastered dynamic frontend injection, figuring out how to let our Python backend seamlessly write and deploy raw `.jsx` D3 components.

### How We Built It
NL2Dash is architected as a monorepo containing:
* **The Intelligence Layer (FastAPI):** A unified backend that orchestrates the LangChain agentic workflows. It bridges the BIRD-Bench SQL execution engine and the PRISM insights engine.
* **The Presentation Layer (React + Vite):** A blazing-fast frontend utilizing TypeScript, Recharts, and raw D3.js. 
* **The Generator Engine:** A custom heuristic template mapper (`dashboard_template.py`) that runs against Pandas Dataframes to execute KPI math (e.g. $ROI = \frac{Net}{Cost} \% $) and outputs dynamic code artifacts for instant UI rendering.

### The Challenges We Faced
1. **Schema Diversity:** The system had to be completely generic. Making our dashboard generator work perfectly across 11 distinctly different databases (from highly normalized financial transactions to toxicology atomic layouts) required robust error handling and pandas dtype inferences.
2. **LLM Hallucinations:** Restricting the AI from outputting invalid SQL or malformed React code. We solved this with strict validation loops and predefined JSON-schema specifications.
3. **Monorepo Consolidation:** Merging two massive distinct projects (BIRD-Bench and PRISM) required massive refactoring to ensure port conflicts and dependency hell were avoided.

## 3. Built With
- **Frontend:** React 19, Vite, TypeScript, D3.js, Recharts, TailwindCSS / Vanilla CSS, Lucide Icons.
- **Backend:** Python 3.10+, FastAPI, Uvicorn.
- **Data & AI:** LangChain, Pandas, NumPy, SQLite, Native LLM SDKs (OpenAI / Gemini).
- **Architecture:** Multi-Agent Orchestration workflow.

## 4. "Try it out" links
- **Live Demo Link:** [Insert Vercel / Hosted Link Here]
- **GitHub Repository:** [https://github.com/Nagasai125/Glance](https://github.com/Nagasai125/Glance)
- **Local Quickstart:** 
  ```bash
  # Execute the wrapper startup script
  ./NL2Dash/start.sh
  ```
  *(Runs Backend on `localhost:8000` and Frontend on `localhost:5173`)*
