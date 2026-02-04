import gradio as gr
import yaml
import shutil
import subprocess
import os
from google.cloud import discoveryengine_v1beta as discoveryengine
from google.api_core.client_options import ClientOptions

# --- CONSTANTS & CONFIG LOADING ---
CONFIG_FILE = "config.yaml"

def load_config():
    """Reads the existing config.yaml to get Project ID and Location."""
    with open(CONFIG_FILE, "r") as f:
        return yaml.safe_load(f)

def save_config(new_config):
    """Writes updates (selected agent, new dataset path) back to config.yaml."""
    with open(CONFIG_FILE, "w") as f:
        yaml.dump(new_config, f, default_flow_style=False)

# --- GOOGLE CLOUD HELPER ---
def list_available_agents():
    """
    Fetches the list of Agents (Engines) from Google Cloud to populate the dropdown.
    Uses the Project ID and Location defined in config.yaml.
    """
    try:
        config = load_config()
        project_id = config['project']['id']
        location = config['project']['location']
        
        # Handle Global vs Regional endpoints (reused logic from your 3_deploy.py)
        client_opts = (ClientOptions(api_endpoint=f"{location}-discoveryengine.googleapis.com") 
                       if location != "global" else None)
        
        client = discoveryengine.EngineServiceClient(client_options=client_opts)
        parent = f"projects/{project_id}/locations/{location}/collections/default_collection"
        
        # API Call to list engines
        request = discoveryengine.ListEnginesRequest(parent=parent)
        page_result = client.list_engines(request=request)
        
        # Return a list of tuples: (Display Name, Engine ID)
        agents = []
        for engine in page_result:
            agents.append((f"{engine.display_name} ({engine.name.split('/')[-1]})", engine.name.split('/')[-1]))
            
        return agents
        
    except Exception as e:
        print(f"Error fetching agents: {e}")
        # Fallback if API fails: return the one currently in config
        current_id = load_config()['agent']['search_engine_id']
        return [(f"Current Configured Agent ({current_id})", current_id)]

# --- PIPELINE EXECUTION ---
def run_pipeline(uploaded_file, selected_agent_id):
    """
    Orchestrates the pipeline execution:
    1. Updates config with new dataset and agent ID.
    2. Runs Evaluate -> Decision -> Deploy.
    3. Returns real-time logs.
    """
    logs = []
    
    # 1. VALIDATION
    if not uploaded_file:
        return "❌ Error: Please upload an eval_dataset.json file."
    if not selected_agent_id:
        return "❌ Error: Please select an Agent."

    try:
        # 2. SETUP: Move uploaded file to a stable path
        dataset_path = "custom_eval_dataset.json"
        shutil.copy(uploaded_file.name, dataset_path)
        logs.append(f"📂 Loaded dataset: {uploaded_file.name} -> {dataset_path}")

        # 3. CONFIG UPDATE
        config = load_config()
        config['evaluation']['dataset_path'] = dataset_path
        config['agent']['search_engine_id'] = selected_agent_id
        config['agent']['source_engine_id'] = selected_agent_id # Update source for deployment too
        save_config(config)
        logs.append(f"⚙️  Updated config.yaml to target Agent ID: {selected_agent_id}\n")

        # 4. EXECUTION HELPER
        def run_script(script_name, step_name):
            logs.append(f"\n--- {step_name} ({script_name}) ---")
            process = subprocess.Popen(
                ["python3", script_name],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            stdout, stderr = process.communicate()
            
            # Add output to logs
            if stdout: logs.append(stdout)
            if stderr: logs.append(f"⚠️ STDERR: {stderr}")
            
            return process.returncode

        # --- STEP 1: EVALUATE ---
        yield "\n".join(logs) + "\n\n🚀 Running Evaluation..."
        exit_code = run_script("1_evaluate.py", "STEP 1: Evaluation")
        if exit_code != 0:
            logs.append("❌ Evaluation Failed. Pipeline Aborted.")
            return "\n".join(logs)

        # --- STEP 2: DECISION ---
        yield "\n".join(logs) + "\n\n📊 Checking Decision Matrix..."
        exit_code = run_script("2_decision.py", "STEP 2: Decision Matrix")
        if exit_code != 0:
            logs.append("⛔ NO-GO Decision. Deployment Skipped.")
            return "\n".join(logs)

        # --- STEP 3: DEPLOY ---
        yield "\n".join(logs) + "\n\n✨ Deploying..."
        exit_code = run_script("3_deploy.py", "STEP 3: Deployment")
        if exit_code != 0:
            logs.append("❌ Deployment Failed.")
        else:
            logs.append("✅ Pipeline Completed Successfully!")

        return "\n".join(logs)

    except Exception as e:
        return f"❌ Critical Error: {str(e)}"

# --- UI LAYOUT ---
with gr.Blocks(title="Agent CI/CD Pipeline") as demo:
    gr.Markdown("# 🤖 Agent Automated Evaluation & Deployment Pipeline")
    gr.Markdown("Upload a test dataset, select an agent, and run the full CI/CD workflow.")
    
    with gr.Row():
        with gr.Column(scale=1):
            # Inputs
            file_input = gr.File(
                label="Upload Evaluation Dataset (JSON)", 
                file_types=[".json"]
            )
            
            # Dropdown: Populated dynamically on load
            agent_dropdown = gr.Dropdown(
                label="Select Agent to Evaluate", 
                choices=list_available_agents(),
                value=lambda: list_available_agents()[0][1] if list_available_agents() else None,
                interactive=True
            )
            
            submit_btn = gr.Button("🚀 Run Pipeline", variant="primary")
        
        with gr.Column(scale=2):
            # Output Logs
            output_log = gr.Textbox(
                label="Pipeline Execution Logs", 
                lines=20, 
                interactive=False,
                autoscroll=True
            )

    # Click Action
    submit_btn.click(
        fn=run_pipeline, 
        inputs=[file_input, agent_dropdown], 
        outputs=output_log
    )

if __name__ == "__main__":
    demo.launch(server_name="0.0.0.0", server_port=7860)