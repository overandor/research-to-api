---
title: Research to API Converter
emoji: 🔬
colorFrom: purple
colorTo: pink
sdk: flask
pinned: false
license: mit
---

# Research to API Converter

Convert research papers and GitHub repositories into accessible API endpoints using AI.

## Features

- **GitHub Repository Analysis**: Clone and analyze any GitHub repo
- **PDF Paper Parsing**: Extract text from research papers
- **LLM-Powered API Generation**: Use Mistral-7B to generate API specifications
- **Auto-Generated Code**: Generate Python Flask API code
- **Downloadable APIs**: Download complete API code as ZIP

## How It Works

1. **Input**: Provide a GitHub URL or upload a PDF research paper
2. **Analysis**: System analyzes the code or paper content
3. **LLM Processing**: Mistral-7B extracts key functionality
4. **API Generation**: REST API specification is generated
5. **Code Generation**: Python Flask code is auto-generated
6. **Download**: Download the complete API project

## Usage

### GitHub Repository
1. Enter GitHub repository URL
2. Click "Generate API from GitHub"
3. View generated endpoints
4. Download or view the code

### Research Paper
1. Upload PDF research paper
2. Click "Generate API from Paper"
3. View generated endpoints
4. Download or view the code

## Configuration

Set these environment variables in your Space settings:

- `SECRET_KEY`: Random secret key for Flask sessions
- `HF_API_KEY`: Your Hugging Face API token for LLM access
- `HF_API_URL`: (Optional) Custom LLM API endpoint

## Local Development

```bash
# Install dependencies
pip install -r requirements.txt

# Run the app
python app.py
```

The app will be available at `http://localhost:7860`

## API Endpoints

- `POST /upload` - Upload GitHub URL or PDF paper
- `GET /api/<api_id>` - Get API specification
- `GET /api/<api_id>/code` - Get generated code
- `GET /api/<api_id>/download` - Download API as ZIP

## Security Notes

⚠️ This is a demo application. For production use:

1. Implement proper authentication
2. Add rate limiting
3. Validate all inputs
4. Use secure file handling
5. Add logging and monitoring
6. Implement proper error handling

## License

MIT
