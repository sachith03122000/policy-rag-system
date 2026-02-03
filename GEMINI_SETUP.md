# Setting Up Google Gemini API

This guide will help you set up the Google Gemini 2.5 Flash Lite API for the RAG system using the REST API.

## Step 1: Get Your Free API Key

1. **Visit Google AI Studio:**
   - Go to: https://makersuite.google.com/app/apikey
   - Sign in with your Google account

2. **Create API Key:**
   - Click "Create API Key"
   - Choose "Create API key in new project" (or select existing project)
   - Copy your API key (starts with `AIza...`)

## Step 2: Configure Your Environment

### Option A: Using .env File (Recommended)

```bash
# Navigate to project directory
cd ~/Desktop/assignment

# Copy the example env file
cp .env.example .env

# Edit .env file
nano .env  # or use any text editor

# Add your API key:
GOOGLE_API_KEY=AIzaSyXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX
```

### Option B: Export Environment Variable

```bash
# Add to your shell profile (~/.bashrc, ~/.zshrc, etc.)
export GOOGLE_API_KEY='AIzaSyXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX'

# Or export for current session only
export GOOGLE_API_KEY='your_actual_key_here'
```

## Step 3: Test Your Setup

```bash
# Activate virtual environment
source venv/bin/activate

# Run the system
python rag_system.py
```

You should see:
```
✓ Gemini API configured successfully (Model: Gemini 2.5 Flash Lite)
```

If you see a warning instead, the system will fall back to simulated responses.

### Why Gemini 2.5 Flash Lite?

This model is chosen for optimal performance:
- ✅ **Fastest response times** - Ideal for interactive Q&A
- ✅ **Cost-effective** - Lower usage against API quotas
- ✅ **High quality** - Still produces excellent results for RAG tasks
- ✅ **Latest version** - Part of Gemini 2.5 family

The system uses the REST API directly for maximum control and transparency.

## Gemini API Free Tier Limits

Google Gemini offers a generous free tier:

| Feature | Free Tier |
|---------|-----------|
| **Requests per minute** | 60 |
| **Requests per day** | 1,500 |
| **Tokens per request** | 32,000 input / 8,000 output |
| **Cost** | **$0** |

This is more than enough for:
- ✅ Development and testing
- ✅ Running all evaluations
- ✅ Interactive Q&A sessions
- ✅ Small-scale demos

## Troubleshooting

### Error: "GOOGLE_API_KEY not found"

**Solution:**
- Make sure your .env file is in the project root directory
- Check that the API key line doesn't have spaces around the `=`
- Verify the key is not wrapped in quotes in the .env file

### Error: "Failed to initialize Gemini"

**Possible causes:**
1. Invalid API key - verify it's correct
2. Network issue - check your internet connection
3. API quota exceeded - check your usage at Google Cloud Console

**Solution:**
- Verify your API key is active at https://makersuite.google.com/app/apikey
- Try regenerating the key if needed
- The system will automatically fall back to simulated responses

### System Uses Simulated Responses

This means Gemini API is not configured. Check:
- [ ] .env file exists and contains GOOGLE_API_KEY
- [ ] API key is valid and active
- [ ] No typos in environment variable name
- [ ] Virtual environment is activated

## Security Best Practices

1. **Never commit .env file to Git**
   - Already added to .gitignore
   - Always use .env.example as template

2. **Don't share your API key**
   - Treat it like a password
   - Regenerate if accidentally exposed

3. **Use project-specific keys**
   - Create separate keys for different projects
   - Easier to track usage and revoke if needed

## Alternative: Continue with Simulated Responses

If you prefer not to set up an API key:

- The system will automatically use simulated responses
- All responses will be prefixed with `[SIMULATED]`
- Great for understanding the prompt engineering
- All evaluation features still work

## Switching LLM Providers

The system is designed to easily swap LLM providers. To use a different LLM:

### OpenAI (GPT-4/3.5):
```python
# In rag_system.py, replace Gemini initialization with:
import openai
openai.api_key = os.getenv("OPENAI_API_KEY")
response = openai.ChatCompletion.create(
    model="gpt-3.5-turbo",
    messages=[{"role": "user", "content": prompt}]
)
```

### Anthropic (Claude):
```python
# In rag_system.py, replace Gemini initialization with:
import anthropic
client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
response = client.messages.create(
    model="claude-3-haiku-20240307",
    messages=[{"role": "user", "content": prompt}]
)
```

### Local (Ollama):
```python
# In rag_system.py, replace Gemini call with:
import requests
response = requests.post("http://localhost:11434/api/generate", json={
    "model": "llama2",
    "prompt": prompt,
    "stream": False
})
```

## Next Steps

Once your API key is configured:

1. **Run interactive mode:**
   ```bash
   python rag_system.py
   ```

2. **Run evaluation:**
   ```bash
   python evaluate.py
   ```

3. **Compare prompt versions:**
   ```bash
   python evaluate.py compare
   ```

Enjoy exploring the RAG system with real LLM generation! 🚀
