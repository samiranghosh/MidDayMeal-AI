# MidDayMeal-AI

A Streamlit app that names the dishes on a school Mid-Day Meal plate, outlines them and scores the plate.
Dishes are named by Gemma 4, an open model (Apache 2.0) that runs on your own machine. The app sends photos to no
outside service and needs no Gemini or Groq key.

## Start Gemma

1. Get `llama-server` from the [llama.cpp releases](https://github.com/ggml-org/llama.cpp/releases). Take the CUDA build
   for an NVIDIA GPU.
2. Download two files from
   [unsloth/gemma-4-26B-A4B-it-GGUF](https://huggingface.co/unsloth/gemma-4-26B-A4B-it-GGUF):
   `gemma-4-26B-A4B-it-UD-Q3_K_M.gguf` (12.7 GB) and `mmproj-F16.gguf` (1.2 GB). The model needs about 14 GB of free
   memory. The accuracy results are for this build, so measure again before using another one.
3. Start it, and leave it running:

   ```
   llama-server -m gemma-4-26B-A4B-it-UD-Q3_K_M.gguf --mmproj mmproj-F16.gguf --host 127.0.0.1 --port 8080 -c 4096 -np 1 --jinja --reasoning-budget 0 --cache-ram 0
   ```

   On an 8 GB GPU that also runs SAM 3, add `-ngl 99 --n-cpu-moe 30`. That keeps most of the model in normal memory.
   On a laptop with an RTX 4060 and 31 GB of memory, lower values such as 26 ran out of memory and were slower.
   Close large programs first: with both models loaded, only about 2 GB of memory was left there.

If Gemma runs on another machine, set `GEMMA_URL` in `.env`, for example `GEMMA_URL=http://10.0.0.5:8080`. The server
has no password, so allow only the app's machine to reach it.

## Start the app

```
pip install -r requirements.txt
streamlit run app.py
```

Dish outlines also need `requirements-sam3.txt` and `HF_TOKEN` in `.env`, to download SAM 3.

## Accuracy

`results/gemma/report.md` has the result on 48 synthetic plates, and `results/baseline` has the earlier Gemini results.
A run on that laptop got
44 of 48 plates fully right, against 42 in the saved report. To measure again, start Gemma and run `python evaluate.py --data <folder> --fresh`.
