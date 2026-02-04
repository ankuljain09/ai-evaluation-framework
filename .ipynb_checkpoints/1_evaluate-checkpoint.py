# import yaml
# import json
# import time
# import pandas as pd
# from abc import ABC, abstractmethod
# from google.api_core.client_options import ClientOptions
# from google.cloud import discoveryengine_v1 as discoveryengine
# import vertexai
# from vertexai.generative_models import GenerativeModel, GenerationConfig

# # Try importing Vertex Eval
# try:
#     from vertexai.evaluation import EvalTask
# except ImportError:
#     print("⚠️ Vertex AI Evaluation SDK not found.")

# def load_config():
#     with open("config.yaml", "r") as f:
#         return yaml.safe_load(f)

# CONFIG = load_config()

# # Initialize Vertex AI
# vertexai.init(project=CONFIG['project']['id'], location=CONFIG['project']['eval_location'])

# # ---------------------------------------------------------
# # AGENT INTERFACE
# # ---------------------------------------------------------
# def query_search_app(query: str) -> str:
#     project_id = CONFIG['project']['id']
#     location = CONFIG['project']['location']
#     engine_id = CONFIG['agent']['search_engine_id']

#     if location == "global":
#         client_options = None
#     else:
#         client_options = ClientOptions(api_endpoint=f"{location}-discoveryengine.googleapis.com")

#     client = discoveryengine.SearchServiceClient(client_options=client_options)
#     serving_config = f"projects/{project_id}/locations/{location}/collections/default_collection/engines/{engine_id}/servingConfigs/default_config"

#     try:
#         request = discoveryengine.SearchRequest(
#             serving_config=serving_config,
#             query=query,
#             page_size=5,
#             content_search_spec=discoveryengine.SearchRequest.ContentSearchSpec(
#                 summary_spec=discoveryengine.SearchRequest.ContentSearchSpec.SummarySpec(
#                     summary_result_count=5,
#                     include_citations=True
#                 )
#             )
#         )
#         response = client.search(request)
        
#         if hasattr(response, 'summary') and response.summary.summary_text:
#             return f"Summary: {response.summary.summary_text}"
            
#         return "No summary generated. (Raw results hidden for brevity)"
#     except Exception as e:
#         return f"API Error: {str(e)}"

# # ---------------------------------------------------------
# # EVALUATORS
# # ---------------------------------------------------------
# class BaseEvaluator(ABC):
#     @abstractmethod
#     def evaluate(self, query, response, golden) -> dict: pass

# class VertexAIEvaluator(BaseEvaluator):
#     def __init__(self):
#         self.metrics = CONFIG['evaluation']['vertex_metrics']
#         print(f"🔹 Initialized Vertex Eval with: {self.metrics}")

#     def evaluate(self, query, response, golden):
#         try:
#             eval_df = pd.DataFrame([{"prompt": query, "response": response, "reference": golden}])
#             task = EvalTask(dataset=eval_df, metrics=self.metrics)
#             result = task.evaluate()
            
#             # Extract Score
#             metrics_row = result.metrics_table.iloc[0].to_dict()
#             primary_metric = self.metrics[0]
            
#             # Vertex scores are naturally 1-5 for these metrics
#             raw_score = metrics_row.get(f"{primary_metric}/score") or metrics_row.get(primary_metric, 0)
            
#             return {
#                 "score": round(raw_score, 2),
#                 "reasoning": metrics_row.get(f"{primary_metric}/explanation", "Vertex Metric"),
#                 "details": str(metrics_row)
#             }
#         except Exception as e:
#             return {"score": 0, "reasoning": f"Eval Error: {str(e)}"}

# class CustomLLMEvaluator(BaseEvaluator):
#     def __init__(self):
#         self.model = GenerativeModel(CONFIG['evaluation']['llm_model'])
    
#     def evaluate(self, query, response, golden):
#         prompt = f"""
#         Rate 1-5. 
#         Query: {query}
#         Golden: {golden}
#         Actual: {response}
#         Output JSON: {{ "score": <int>, "reasoning": "<string>" }}
#         """
#         try:
#             res = self.model.generate_content(prompt, generation_config={"response_mime_type": "application/json"})
#             return json.loads(res.text)
#         except:
#             return {"score": 0, "reasoning": "Parse Error"}

# # ---------------------------------------------------------
# # MAIN EXECUTION
# # ---------------------------------------------------------
# def main():
#     print("🚀 Starting Evaluation...")
    
#     # 1. Load Data
#     with open(CONFIG['evaluation']['dataset_path']) as f:
#         data = json.load(f)

#     # 2. Select Evaluator
#     if CONFIG['evaluation']['type'] == "vertex_ai_eval":
#         evaluator = VertexAIEvaluator()
#     else:
#         evaluator = CustomLLMEvaluator()

#     results = []
    
#     for item in data:
#         print(f"   Processing: {item['query'][:50]}...")
#         sys_resp = query_search_app(item['query'])
        
#         if "API Error" in sys_resp:
#             eval_res = {"score": 0, "reasoning": "Agent Failed"}
#         else:
#             eval_res = evaluator.evaluate(item['query'], sys_resp, item['golden_answer'])
            
#         results.append({
#             "query": item['query'],
#             "score": eval_res['score'],
#             "reasoning": eval_res['reasoning'],
#             "system_response": sys_resp
#         })
#         time.sleep(1)

#     # 3. Save Results
#     df = pd.DataFrame(results)
#     out_file = CONFIG['evaluation']['output_file']
#     df.to_csv(out_file, index=False)
#     print(f"✅ Evaluation Complete. Saved to {out_file}")

# if __name__ == "__main__":
#     main()

import yaml
import json
import time
import pandas as pd
from abc import ABC, abstractmethod
from google.api_core.client_options import ClientOptions
from google.cloud import discoveryengine_v1 as discoveryengine
import vertexai
from vertexai.generative_models import GenerativeModel, GenerationConfig

# Try importing Vertex Eval
try:
    from vertexai.evaluation import EvalTask
except ImportError:
    print("⚠️ Vertex AI Evaluation SDK not found.")

def load_config():
    with open("config.yaml", "r") as f:
        return yaml.safe_load(f)

CONFIG = load_config()

# Initialize Vertex AI
vertexai.init(project=CONFIG['project']['id'], location=CONFIG['project']['eval_location'])

# ---------------------------------------------------------
# AGENT INTERFACE (UPDATED)
# ---------------------------------------------------------
def query_search_app(query: str) -> str:
    """
    Calls Discovery Engine. 
    Fix: Falls back to Snippets/Structured Data if Summary is missing.
    """
    project_id = CONFIG['project']['id']
    location = CONFIG['project']['location']
    engine_id = CONFIG['agent']['search_engine_id']

    # Handle Endpoint logic for "us", "eu" vs "global"
    if location == "global":
        client_options = None
    else:
        client_options = ClientOptions(api_endpoint=f"{location}-discoveryengine.googleapis.com")

    client = discoveryengine.SearchServiceClient(client_options=client_options)
    serving_config = f"projects/{project_id}/locations/{location}/collections/default_collection/engines/{engine_id}/servingConfigs/default_config"

    try:
        request = discoveryengine.SearchRequest(
            serving_config=serving_config,
            query=query,
            page_size=5,
            content_search_spec=discoveryengine.SearchRequest.ContentSearchSpec(
                # Request BOTH Snippets and Summary
                snippet_spec=discoveryengine.SearchRequest.ContentSearchSpec.SnippetSpec(
                    return_snippet=True
                ),
                summary_spec=discoveryengine.SearchRequest.ContentSearchSpec.SummarySpec(
                    summary_result_count=5,
                    include_citations=True,
                    ignore_adversarial_query=False, 
                    ignore_non_summary_seeking_query=False
                )
            )
        )
        response_pager = client.search(request)
        
        # --- PRIORITY 1: Check for Generative Summary ---
        if hasattr(response_pager, 'summary') and response_pager.summary.summary_text:
            msg = response_pager.summary.summary_text
            if "summary could not be generated" not in msg:
                return f"Summary: {msg}"

        # --- PRIORITY 2: Fallback to Snippets/Structured Data ---
        extracted_data = []
        for result in response_pager:
            doc_data = ""
            
            # A. Try Structured Data (for DBs/CSVs)
            if result.document.struct_data:
                fields = []
                for key, value in result.document.struct_data.items():
                    val = str(value)
                    if len(val) < 200: # Limit field length
                        fields.append(f"{key}: {val}")
                doc_data = " | ".join(fields)
                
            # B. Try Snippets (for PDFs/Websites)
            elif result.document.derived_struct_data:
                snippets = result.document.derived_struct_data.get('snippets', [])
                if snippets:
                    snippet_text = snippets[0].get('snippet', '')
                    if snippet_text:
                        doc_data = snippet_text

            if doc_data:
                extracted_data.append(f"Result {len(extracted_data)+1}: [{doc_data}]")
                
        if extracted_data:
            return "Raw Search Results:\n" + "\n".join(extracted_data)
            
        return "No results found."
        
    except Exception as e:
        return f"API Error: {str(e)}"

# ---------------------------------------------------------
# EVALUATORS
# ---------------------------------------------------------
class BaseEvaluator(ABC):
    @abstractmethod
    def evaluate(self, query, response, golden) -> dict: pass

class VertexAIEvaluator(BaseEvaluator):
    def __init__(self):
        self.metrics = CONFIG['evaluation']['vertex_metrics']
        print(f"🔹 Initialized Vertex Eval with: {self.metrics}")

    def evaluate(self, query, response, golden):
        try:
            eval_df = pd.DataFrame([{"prompt": query, "response": response, "reference": golden}])
            task = EvalTask(dataset=eval_df, metrics=self.metrics)
            result = task.evaluate()
            
            # Extract Score
            metrics_row = result.metrics_table.iloc[0].to_dict()
            primary_metric = self.metrics[0]
            
            # Handle score key variations
            raw_score = metrics_row.get(f"{primary_metric}/score") 
            if raw_score is None:
                raw_score = metrics_row.get(primary_metric, 0)
            
            # Scale fix: If Vertex returns 0-1, multiply by 5. If 1-5, keep as is.
            # Usually 'summarization_quality' is 1-5.
            final_score = round(raw_score, 2)
            
            return {
                "score": final_score,
                "reasoning": metrics_row.get(f"{primary_metric}/explanation", "Vertex Metric"),
                "details": str(metrics_row)
            }
        except Exception as e:
            return {"score": 0, "reasoning": f"Eval Error: {str(e)}"}

class CustomLLMEvaluator(BaseEvaluator):
    def __init__(self):
        self.model = GenerativeModel(CONFIG['evaluation']['llm_model'])
    
    def evaluate(self, query, response, golden):
        prompt = f"""
        You are an evaluator.
        Query: {query}
        Golden Answer: {golden}
        Actual Response: {response}
        
        If the "Actual Response" contains "Raw Search Results", check if the Golden Answer is present in those results.
        
        Output JSON Only: {{ "score": <int 1-5>, "reasoning": "<string>" }}
        """
        try:
            res = self.model.generate_content(prompt, generation_config={"response_mime_type": "application/json"})
            return json.loads(res.text)
        except:
            return {"score": 0, "reasoning": "Parse Error"}

# ---------------------------------------------------------
# MAIN EXECUTION
# ---------------------------------------------------------
def main():
    print("🚀 Starting Evaluation...")
    
    # 1. Load Data
    with open(CONFIG['evaluation']['dataset_path']) as f:
        data = json.load(f)

    # 2. Select Evaluator
    if CONFIG['evaluation']['type'] == "vertex_ai_eval":
        evaluator = VertexAIEvaluator()
    else:
        evaluator = CustomLLMEvaluator()

    results = []
    
    for item in data:
        print(f"   Processing: {item['query'][:50]}...")
        sys_resp = query_search_app(item['query'])
        
        if "API Error" in sys_resp:
            eval_res = {"score": 0, "reasoning": "Agent Failed"}
        else:
            eval_res = evaluator.evaluate(item['query'], sys_resp, item['golden_answer'])
            
        results.append({
            "query": item['query'],
            "score": eval_res['score'],
            "reasoning": eval_res['reasoning'],
            "system_response": sys_resp
        })
        time.sleep(1)

    # 3. Save Results
    df = pd.DataFrame(results)
    out_file = CONFIG['evaluation']['output_file']
    df.to_csv(out_file, index=False)
    print(f"✅ Evaluation Complete. Saved to {out_file}")

if __name__ == "__main__":
    main()