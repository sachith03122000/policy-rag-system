# Development Notes

## Prompt iterations

Started with a simple prompt (v1) but it had issues:
- Sometimes made stuff up when it didn't know
- Answers weren't consistent
- No clear way to cite sources

V2 fixes this by:
- Being explicit about "ONLY use the context"
- Requiring a specific format (Answer/Source/Note)
- Telling it what to do when info is missing

The "ONLY" keyword made a big difference - hallucinations dropped a lot.

## Chunking strategy

Fixed at 500 chars because:
- Policies are pretty structured (sections, paragraphs)
- Smaller chunks lost too much context
- Bigger chunks made retrieval less accurate

50 char overlap helps when sentences span chunk boundaries.

## Why Gemini

Needed something free. Options were:
- OpenAI → costs money
- Anthropic → costs money
- Ollama → have to run locally, slower
- Gemini → free tier is generous, fast enough

Using Flash Lite specifically because it's the fastest model and quality is fine for this use case.

## API implementation

Using REST API directly instead of the SDK because:
- More transparent (can see exactly what's being sent)
- Lighter weight (one less dependency)
- Easier to debug

## Fallback responses

When API isn't available, system uses simple pattern matching. Not great but better than crashing.

Marks responses with `[FALLBACK]` so it's clear they're not real LLM responses.

## Evaluation approach

Made 8 test questions covering different scenarios:
- Easy questions (clear answers in docs)
- Tricky questions (partial info)
- Questions outside scope

Simple scoring:
- Does it answer correctly?
- Does it cite sources?
- Is format consistent?

Not super scientific but good enough to show it works.

## What I'd do differently

If starting over:
1. Build eval set first (helps guide development)
2. Test more chunk sizes before settling on 500
3. Add reranking from the start (not hard, big improvement)

## Issues encountered

- First used 300 char chunks → too fragmented
- Forgot to handle "no results found" case initially
- Had to tune similarity threshold (0.3 works ok)

## Things that worked well

- Gemini's output quality is actually pretty good
- Structured prompt format helps a lot
- FAISS is super fast even without optimization
