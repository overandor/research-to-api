import os
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from flask import Flask, render_template, request, jsonify, send_file
from werkzeug.utils import secure_filename
import requests
from datetime import datetime

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'dev-secret-key')

# Configuration
UPLOAD_FOLDER = 'uploads'
GENERATED_FOLDER = 'generated_apis'
ALLOWED_EXTENSIONS = {'pdf'}
HF_API_URL = os.environ.get('HF_API_URL', 'https://api-inference.huggingface.co/models/mistralai/Mistral-7B-Instruct-v0.2')
HF_API_KEY = os.environ.get('HF_API_KEY', '')

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(GENERATED_FOLDER, exist_ok=True)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def call_llm(prompt):
    """Call Hugging Face LLM API"""
    if not HF_API_KEY:
        return "Error: HF_API_KEY not configured"
    
    try:
        headers = {"Authorization": f"Bearer {HF_API_KEY}"}
        response = requests.post(HF_API_URL, headers=headers, json={"inputs": prompt}, timeout=60)
        
        if response.status_code == 200:
            result = response.json()
            if isinstance(result, list) and len(result) > 0:
                return result[0].get('generated_text', 'No response')
            return str(result)
        else:
            return f"LLM API error: {response.status_code} - {response.text}"
    except Exception as e:
        return f"LLM call failed: {str(e)}"

def clone_github_repo(url, dest_dir):
    """Clone a GitHub repository"""
    try:
        # Clean URL
        if url.endswith('.git'):
            url = url[:-4]
        
        subprocess.run(['git', 'clone', url, dest_dir], check=True, capture_output=True, text=True)
        return True, None
    except subprocess.CalledProcessError as e:
        return False, e.stderr
    except Exception as e:
        return False, str(e)

def analyze_repo_structure(repo_path):
    """Analyze repository structure and key files"""
    repo_path = Path(repo_path)
    analysis = {
        'structure': [],
        'key_files': [],
        'languages': set(),
        'readme': None
    }
    
    # Get directory structure
    for item in repo_path.rglob('*'):
        if item.is_file():
            rel_path = item.relative_to(repo_path)
            analysis['structure'].append(str(rel_path))
            
            # Detect language by extension
            ext = item.suffix.lower()
            if ext in ['.py', '.js', '.ts', '.java', '.cpp', '.c', '.go', '.rs']:
                analysis['languages'].add(ext[1:])
            
            # Identify key files
            if item.name.lower() in ['readme.md', 'readme.txt']:
                try:
                    with open(item, 'r', encoding='utf-8', errors='ignore') as f:
                        analysis['readme'] = f.read()
                except:
                    pass
            elif item.name.lower() in ['main.py', 'app.py', 'index.js', 'main.go', 'lib.rs']:
                analysis['key_files'].append(str(rel_path))
    
    analysis['languages'] = list(analysis['languages'])
    return analysis

def extract_pdf_text(pdf_path):
    """Extract text from PDF"""
    try:
        import PyPDF2
        text = ""
        with open(pdf_path, 'rb') as file:
            reader = PyPDF2.PdfReader(file)
            for page in reader.pages:
                text += page.extract_text() + "\n"
        return text
    except ImportError:
        return "Error: PyPDF2 not installed"
    except Exception as e:
        return f"Error reading PDF: {str(e)}"

def generate_api_from_analysis(analysis, source_type):
    """Generate API endpoints based on analysis"""
    prompt = f"""Based on the following {source_type} analysis, generate a REST API specification in JSON format.

{json.dumps(analysis, indent=2)}

Generate a JSON API spec with:
1. API name and description
2. Base URL
3. Endpoints with:
   - Method (GET, POST, PUT, DELETE)
   - Path
   - Description
   - Parameters (query, path, body)
   - Response format

Return ONLY valid JSON, no other text."""

    response = call_llm(prompt)
    
    # Try to extract JSON from response
    try:
        # Find JSON in response
        start = response.find('{')
        end = response.rfind('}') + 1
        if start != -1 and end > start:
            json_str = response[start:end]
            return json.loads(json_str)
    except:
        pass
    
    # Fallback: return basic structure
    return {
        "name": f"{source_type} API",
        "description": "Auto-generated API",
        "base_url": "/api/v1",
        "endpoints": [
            {
                "method": "GET",
                "path": "/status",
                "description": "API status endpoint",
                "parameters": [],
                "response": {"status": "ok"}
            }
        ]
    }

def generate_python_api(api_spec):
    """Generate Python Flask API code from spec"""
    code = f'''from flask import Flask, request, jsonify

app = Flask(__name__)
app.name = "{api_spec.get('name', 'Generated API')}"

@app.route('/api/v1/status')
def status():
    return jsonify({{"status": "ok", "service": "{api_spec.get('name', 'API')}"}})

'''

    for endpoint in api_spec.get('endpoints', []):
        method = endpoint.get('method', 'GET').lower()
        path = endpoint.get('path', '/')
        desc = endpoint.get('description', '')
        
        code += f'''
@app.route('{path}', methods=['{method.upper()}'])
def {method}_{path.replace('/', '_').replace('-', '_').lstrip('_')}():
    """
    {desc}
    """
    # TODO: Implement endpoint logic
    return jsonify({{"message": "{desc}", "endpoint": "{path}"}})

'''

    code += '''
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
'''
    return code

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/upload', methods=['POST'])
def upload():
    source_type = request.form.get('type')
    
    if source_type == 'github':
        github_url = request.form.get('url')
        if not github_url:
            return jsonify({'error': 'GitHub URL required'}), 400
        
        # Clone repo
        temp_dir = tempfile.mkdtemp()
        success, error = clone_github_repo(github_url, temp_dir)
        
        if not success:
            shutil.rmtree(temp_dir, ignore_errors=True)
            return jsonify({'error': f'Failed to clone repo: {error}'}), 400
        
        # Analyze
        analysis = analyze_repo_structure(temp_dir)
        
        # Generate API
        api_spec = generate_api_from_analysis(analysis, 'GitHub Repository')
        
        # Generate code
        api_code = generate_python_api(api_spec)
        
        # Save
        api_id = datetime.now().isoformat()
        api_dir = os.path.join(GENERATED_FOLDER, api_id)
        os.makedirs(api_dir, exist_ok=True)
        
        with open(os.path.join(api_dir, 'api_spec.json'), 'w') as f:
            json.dump(api_spec, f, indent=2)
        
        with open(os.path.join(api_dir, 'app.py'), 'w') as f:
            f.write(api_code)
        
        with open(os.path.join(api_dir, 'analysis.json'), 'w') as f:
            json.dump(analysis, f, indent=2)
        
        shutil.rmtree(temp_dir, ignore_errors=True)
        
        return jsonify({
            'success': True,
            'api_id': api_id,
            'api_spec': api_spec,
            'analysis': analysis
        })
    
    elif source_type == 'paper':
        if 'file' not in request.files:
            return jsonify({'error': 'No file uploaded'}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        if not allowed_file(file.filename):
            return jsonify({'error': 'Only PDF files allowed'}), 400
        
        filename = secure_filename(file.filename)
        filepath = os.path.join(UPLOAD_FOLDER, filename)
        file.save(filepath)
        
        # Extract text
        text = extract_pdf_text(filepath)
        
        analysis = {
            'type': 'research_paper',
            'filename': filename,
            'text_length': len(text),
            'text_preview': text[:5000] if len(text) > 5000 else text
        }
        
        # Generate API
        api_spec = generate_api_from_analysis(analysis, 'Research Paper')
        
        # Generate code
        api_code = generate_python_api(api_spec)
        
        # Save
        api_id = datetime.now().isoformat()
        api_dir = os.path.join(GENERATED_FOLDER, api_id)
        os.makedirs(api_dir, exist_ok=True)
        
        with open(os.path.join(api_dir, 'api_spec.json'), 'w') as f:
            json.dump(api_spec, f, indent=2)
        
        with open(os.path.join(api_dir, 'app.py'), 'w') as f:
            f.write(api_code)
        
        with open(os.path.join(api_dir, 'analysis.json'), 'w') as f:
            json.dump(analysis, f, indent=2)
        
        os.remove(filepath)
        
        return jsonify({
            'success': True,
            'api_id': api_id,
            'api_spec': api_spec,
            'analysis': analysis
        })
    
    return jsonify({'error': 'Invalid source type'}), 400

@app.route('/api/<api_id>')
def get_api(api_id):
    api_dir = os.path.join(GENERATED_FOLDER, api_id)
    if not os.path.exists(api_dir):
        return jsonify({'error': 'API not found'}), 404
    
    with open(os.path.join(api_dir, 'api_spec.json'), 'r') as f:
        api_spec = json.load(f)
    
    return jsonify(api_spec)

@app.route('/api/<api_id>/code')
def get_api_code(api_id):
    api_dir = os.path.join(GENERATED_FOLDER, api_id)
    if not os.path.exists(api_dir):
        return jsonify({'error': 'API not found'}), 404
    
    with open(os.path.join(api_dir, 'app.py'), 'r') as f:
        code = f.read()
    
    return jsonify({'code': code})

@app.route('/api/<api_id>/download')
def download_api(api_id):
    api_dir = os.path.join(GENERATED_FOLDER, api_id)
    if not os.path.exists(api_dir):
        return jsonify({'error': 'API not found'}), 404
    
    # Create zip
    import zipfile
    import io
    
    memory_file = io.BytesIO()
    with zipfile.ZipFile(memory_file, 'w', zipfile.ZIP_DEFLATED) as zf:
        for file_path in Path(api_dir).rglob('*'):
            if file_path.is_file():
                zf.write(file_path, file_path.name)
    
    memory_file.seek(0)
    return send_file(
        memory_file,
        mimetype='application/zip',
        as_attachment=True,
        download_name=f'api_{api_id}.zip'
    )

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=7860, debug=True)
