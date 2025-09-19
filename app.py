import json, os
import google.generativeai as genai
from flask import Flask, request, jsonify

app = Flask(__name__)

genai.configure(api_key=os.getenv("GEMINI_API_KEY"))



def extract_source_name(raw_text):
    """Use Gemini API to extract and return source name."""
    model = genai.GenerativeModel("gemini-2.0-flash-lite")
    
    prompt = f"""
    Extract the name of the publisher, page, or media outlet from the following social media post. 
    The source name is usually found:
    - At the beginning of the text, before any timestamps or post content.
    - Before or near phrases like "· Xh ·" (e.g., "BBC News · 2h ·").
    - After phrases like "Published by [source name]" or "Posted by [source name]".
    - If multiple names appear, choose the one that appears first in the structure before the actual content.

    Text:
    "{raw_text}"    

    Return only the source name, without additional text.
    """
    
    response = model.generate_content(prompt)
    return response.text.strip()



def calculate_source(data):

    factual_points = {
        "very high": 4,
        "high": 3,
        "mostly factual": 2,
        "mixed": 1,
        "low": 0
    }
    bias_points = {
        "least biased": 3,
        "pro-science": 3,
        "right-center": 2,
        "left-center": 2,
        "left": 1,
        "right": 1,
        "questionable": 0,
        "conspiracy": 0,
        "pseudoscience": 0
    }

    traffic_points = {
        "high traffic": 2,
        "medium traffic": 1,
        "minimal traffic": 0
    }
    factual = data["factual_reporting"].lower()
    bias = data["bias"].lower()
    traffic = data["popularity"].lower()
    press_freedom = data.get("press_freedom", "").lower()


    score = 0
    score += factual_points.get(factual, 0)
    score += bias_points.get(bias, 0)
    score += traffic_points.get(traffic, 0)

    if "limited freedom" in press_freedom:
        score -= 1
    elif "total oppression" in press_freedom:
        score -= 2

    score = max(score, 0)
    # print(f"Calculated raw score: {score}")

    raw = round(score * 0.1, 2)

    final_score = (raw * 100) * 0.72
    # print(f"Final score after multiplication: {final_score}")

    return final_score


def check_source_credibility(source_name):
    """Check source credibility using MBFC database."""
    default_result = {
        "credibility": "low credibility",
        "reason": "Source not found in MBFC database",
        "factual_reporting": "low",
        "bias": "questionable",
        "popularity": "minimal traffic",
        "press_freedom": "limited freedom"
    }
    if not source_name:
        return {"credibility": "low credibility", "reason": "Source name not provided"}
    
    # Correct file path
    json_file = 'MBFC/mbfc_with_site_names.json'
    if not os.path.exists(json_file):
        return {"credibility": "low credibility", "reason": "No source database available"}
    
    if not isinstance(source_name, str):
        return default_result
    source_name = source_name.lower().strip()
    
    try:
        with open(json_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
            
        for source in data:
            # Check both site_name and source fields
            if (source_name in source.get('site_name', '').lower() or 
                source_name in source.get('source', '').lower()):
                # Return the MBFC credibility rating if found
                credibility = source.get('mbfc_credibility_rating', 'low credibility')

                source["credibility"] = credibility
                source["reason"] = "Source verified by MBFC"
                return source
                
    except Exception as e:
        print(f"Error reading source file: {str(e)}")
    
    return default_result

@app.route("/")
def home():
    return jsonify({"message": "✅ Source Credibility API running on Render"})


@app.route("/extract-source", methods=["POST"])
def api_extract_source():
    data = request.get_json()
    text = data.get("text", "")
    source_name = extract_source_name(text)
    return jsonify({"source_name": source_name})


@app.route("/check-credibility", methods=["POST"])
def api_check_credibility():
    data = request.get_json()
    source_name = data.get("source_name", "")
    result = check_source_credibility(source_name)
    result["score"] = calculate_source(result)
    return jsonify(result)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)