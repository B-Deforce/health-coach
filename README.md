# Project overview

This project implements a health and sleep coaching system using **real-world Oura data** and a **multi-agent roundtable** of AI experts.  
Each agent represents a well-known specialist (Dr. Attia, Dr. Huberman, Dr. Walker) and provides conditioned insights on Oura sleep data.  
A moderator agent orchestrates the discussion, and a synthesizer agent summarizes the results into a final recommendation.

![App Screenshot](./assets/example.png)

# Key Components
- **Agents**: Expert AIs, configured via YAML (name, instructions, model).  
- **Moderator**: Coordinates the discussion by invoking agents and collecting their insights.  
- **Synthesizer**: Summarizes the full roundtable output into a coherent message.  
- **Oura Integration**: Collects sleep and readiness data from the Oura Cloud API.  
- **Streamlit App (`main.py`)**: Simple UI for selecting experts, fetching Oura data, and displaying the insights.  


# Usage
This project uses `uv` for dependency management.  
Dependencies are defined in `pyproject.toml` and locked in `uv.lock`.

To install and run:

```bash
uv sync
```
2. **Environment Setup**: Ensure you have the necessary environment variables set up using a `.env` file (e.g. `OPENAI_API_KEY`, `OURA_TOKEN` (see [Oura docs](https://cloud.ouraring.com/v2/docs))). 
2. **Configuration**: Define your agents in the `configs/agents` directory using YAML files.
3. **Launch the App**: Launch the Streamlit app with:

```bash
uv run streamlit run python main.py
```