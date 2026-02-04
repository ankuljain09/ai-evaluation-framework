import yaml
import datetime
from google.cloud import discoveryengine_v1beta as discoveryengine
from google.api_core.client_options import ClientOptions

def load_config():
    with open("config.yaml", "r") as f:
        return yaml.safe_load(f)

CONFIG = load_config()

PROJECT_ID = CONFIG['project']['id']
LOCATION = CONFIG['project']['location']
SOURCE_AGENT_ID = CONFIG['agent']['source_engine_id']

def clone_agent():
    print(f"\n🔄 INITIATING DEPLOYMENT FOR: {SOURCE_AGENT_ID}")
    
    # 1. Setup Clients
    client_opts = ClientOptions(api_endpoint=f"{LOCATION}-discoveryengine.googleapis.com") if LOCATION != "global" else None
    engine_client = discoveryengine.EngineServiceClient(client_options=client_opts)
    
    source_path = engine_client.engine_path(PROJECT_ID, LOCATION, "default_collection", SOURCE_AGENT_ID)

    try:
        source_engine = engine_client.get_engine(name=source_path)
    except Exception as e:
        print(f"❌ Error: Could not find source agent: {e}")
        return

    # 2. Prepare Config
    timestamp = datetime.datetime.now().strftime("%Y%m%d-%H%M")
    new_engine_id = f"{SOURCE_AGENT_ID}-prod-{timestamp}"[:60] # Ensure ID isn't too long
    new_display_name = f"{source_engine.display_name} (Prod {timestamp})"

    print(f"   Target ID: {new_engine_id}")

    # Sanitize Configs (Create fresh objects)
    new_common_config = discoveryengine.Engine.CommonConfig(
        company_name=source_engine.common_config.company_name
    )
    
    # Handle Chat Config
    new_chat_config = None
    if source_engine.chat_engine_config:
        src_agent = source_engine.chat_engine_config.agent_creation_config
        new_chat_config = discoveryengine.Engine.ChatEngineConfig(
            agent_creation_config=discoveryengine.Engine.ChatEngineConfig.AgentCreationConfig(
                business=src_agent.business,
                default_language_code=src_agent.default_language_code,
                time_zone=src_agent.time_zone,
            )
        )

    # Handle Search Config
    new_search_config = None
    if source_engine.search_engine_config:
        new_search_config = discoveryengine.Engine.SearchEngineConfig(
            search_tier=source_engine.search_engine_config.search_tier,
            search_add_ons=source_engine.search_engine_config.search_add_ons
        )

    new_engine = discoveryengine.Engine(
        display_name=new_display_name,
        solution_type=source_engine.solution_type,
        industry_vertical=source_engine.industry_vertical,
        data_store_ids=source_engine.data_store_ids,
        common_config=new_common_config,
        chat_engine_config=new_chat_config,
        search_engine_config=new_search_config
    )

    # 3. Deploy
    print("   Deploying new agent (Wait ~1-2 mins)...")
    parent = f"projects/{PROJECT_ID}/locations/{LOCATION}/collections/default_collection"
    
    op = engine_client.create_engine(
        parent=parent,
        engine=new_engine,
        engine_id=new_engine_id
    )
    
    result = op.result(timeout=300)
    print(f"✅ DEPLOYMENT SUCCESSFUL: {result.name}")

if __name__ == "__main__":
    clone_agent()