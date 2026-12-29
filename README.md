# MidDayMeal-AI

A Streamlit app that names the dishes on a school Mid-Day Meal plate, outlines them and scores the plate.

- **Dish names:** Gemma 4 26B, an open model (Apache 2.0) that runs on your own machine.
- **Dish outlines (optional):** SAM 3 from Meta, also on your own machine.
- **Privacy:** the app sends photos to no outside service. It needs no Gemini or Groq key.
- **Status:** prototype. See [Known limits](#known-limits).

Contents: [What you need](#what-you-need) · [First-time setup](#first-time-setup) ·
[Start the app](#start-the-app) · [Use the app](#use-the-app) · [Known limits](#known-limits) ·
[Troubleshooting](#troubleshooting) · [Tests and accuracy](#tests-and-accuracy) · [Files](#files)

## What you need

- Python 3.13 (tested with 3.13.7) and Git
- Disk space: about 14 GB for Gemma, plus 3.4 GB for SAM 3 and several GB for PyTorch
- About 14 GB of free memory for Gemma
- An NVIDIA GPU is optional, but without one each photo takes minutes instead of seconds

The app was tested on a Windows laptop with an RTX 4060 (8 GB) and 31 GB of memory. The commands below are for Windows
PowerShell. Where Linux or macOS differs, the step says so.

## First-time setup

### 1. Get the code and install the packages

```powershell
git clone https://github.com/samiranghosh/MidDayMeal-AI.git
cd MidDayMeal-AI
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

On Linux or macOS, use `python3.13 -m venv .venv`, and `.venv/bin/python` in place of `.\.venv\Scripts\python.exe`
everywhere below.

### 2. Get Gemma

1. Make a folder outside the repository, for example `C:\gemma`.
2. From the [llama.cpp releases](https://github.com/ggml-org/llama.cpp/releases), download the build for your computer
   and unzip it into that folder:
   - NVIDIA GPU: the `win-cuda` zip **and** the `cudart` zip with the same CUDA version. Unzip both into the same folder.
   - No NVIDIA GPU: the `win-cpu-x64` zip.
3. From [unsloth/gemma-4-26B-A4B-it-GGUF](https://huggingface.co/unsloth/gemma-4-26B-A4B-it-GGUF/tree/main), download
   these two files into the same folder:
   - `gemma-4-26B-A4B-it-UD-Q3_K_M.gguf` (12.7 GB)
   - `mmproj-F16.gguf` (1.2 GB)

The accuracy results are for this exact build. Measure again before using another one.

### 3. Set up dish outlines (optional)

Without this step the app still names dishes and scores plates. It only leaves out the outlines.

1. Install PyTorch. On Windows with an NVIDIA GPU, install it from PyTorch's own index first. The normal Windows
   package has no GPU support.

   ```powershell
   .\.venv\Scripts\python.exe -m pip install torch==2.16.0 torchvision==0.29.2 --index-url https://download.pytorch.org/whl/cu132
   ```

2. Install the rest (on every computer):

   ```powershell
   .\.venv\Scripts\python.exe -m pip install -r requirements-sam3.txt
   ```

3. Sign in to Hugging Face, open [facebook/sam3](https://huggingface.co/facebook/sam3), and accept the terms to request
   access. Access is approved by hand, so it can take a while.
4. Create a token with the **Read** type at <https://huggingface.co/settings/tokens>.
5. Create a file named `.env` in the repository folder, next to `app.py`, with this line:

   ```
   HF_TOKEN=your_token_here
   ```

SAM 3 (3.4 GB) downloads by itself the first time the app outlines a plate.

### Settings in `.env`

| Name | Needed | What it is |
|---|---|---|
| `HF_TOKEN` | Only for dish outlines | Hugging Face token, used to download SAM 3 |
| `GEMMA_URL` | Only if Gemma runs on another machine | For example `http://10.0.0.5:8080`. The default is `http://127.0.0.1:8080` |

**Never commit `.env` or paste a key into code, an issue or a chat.** Git already ignores the file, and this repository is public.
If a key is ever committed, revoke it straight away: deleting the file does not remove it from the history.

## Start the app

Nothing starts by itself after a restart. Close large programs first, then open two PowerShell windows and keep both open.

**Window 1: Gemma.** Start this first.

```powershell
cd C:\gemma
.\llama-server.exe -m gemma-4-26B-A4B-it-UD-Q3_K_M.gguf --mmproj mmproj-F16.gguf --host 127.0.0.1 --port 8080 -c 4096 -np 1 --jinja --reasoning-budget 0 --cache-ram 0 -ngl 99 --n-cpu-moe 30
```

- `-ngl 99 --n-cpu-moe 30` is for an 8 GB GPU that also runs SAM 3. It keeps most of the model in normal memory. On the
  test laptop, lower values such as 26 ran out of memory and were slower.
- Without a GPU, leave out `-ngl 99 --n-cpu-moe 30`.
- Gemma is ready when <http://127.0.0.1:8080/health> shows `{"status":"ok"}`.

**Window 2: the app.** Run this in the repository folder.

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address localhost
```

Open <http://localhost:8501>. To stop, press Ctrl+C in each window.

- `--server.address localhost` keeps the app on this computer. Without it, others on the same network can open the app,
  which has no login.
- If Gemma runs on another machine, its server has no password either. Allow only the app's machine to reach it.

**Update to the latest version:** stop the app, run `git pull`, repeat the `pip install` commands you used in setup, then start it again.

## Use the app

1. Choose the school, or **Other** to type a name.
2. Upload a JPG or PNG photo of one whole, freshly served plate, taken from above in good light.
3. Click **Analyze Food Plate**. On the test laptop this takes about 18 seconds with outlines, and about 40 for the first photo.
   A plate with egg, or with a dish named as a sweet, egg curry or mixed vegetables, takes a few seconds more.
4. Check the dishes. Correct a food group or untick a wrong item, and the score updates.

### Photos the app declines

These get a "Not evaluated" message instead of a score:

| Photo shows | Why | Checked by |
|---|---|---|
| A person, even without a face | Privacy of children and staff | Small local detectors, then Gemma |
| An ID card, name, roll list or other personal information | Privacy | Gemma |
| Food on a screen or printed page | Only real plates count | Gemma |
| Blur | Dishes cannot be told apart | Sharpness check, then Gemma |
| Cooking pots or serving buckets | Only served plates are scored | Gemma |
| More than one plate | One plate is scored at a time | Gemma |
| Only part of the plate | Dishes may be missing | Gemma |
| A partly eaten plate | Only freshly served plates are scored | Gemma |
| No food | Nothing to score | Gemma |

### Dishes that get a second look

- **Egg Curry:** a close-up decides between egg and chicken. Chicken Jhol is reported as Chicken Curry.
- **Mixed Seasonal Vegetable Curry:** a close-up decides between cooked vegetables and raw Salad. Salad counts as a vegetable.
- **Sweets or Payesh:** a close-up catches a fried egg.
- **Closed packs:** a separate question looks for ice cream, which counts as an extra item. It adds about 2 seconds to every plate.

### How eggs are counted

- Half an egg shows as 1/2 egg, a whole egg as 1 egg, and two halves as 1 egg. Three halves are 1 1/2 eggs.
- The number of eggs does not change the score.

### How the score works

- It is the weighted sum of four parts: food diversity, protein sources, vegetables and extra items.
- 85 and above is Good, 60 to 84 Needs improvement, below 60 Poor.
- To set the weights, edit the six judgments in `ahp.py`, then run `.\.venv\Scripts\python.exe ahp.py` to check that they are consistent.

## Known limits

- **Tested on synthetic plates only.** Accuracy on real school photos is not known.
- **The scoring weights are placeholders** (0.25 each) until real judgments are entered in `ahp.py`.
- **The score covers only the variety of food seen.** It does not measure portions, nutrition or food safety. A person must confirm the result.
- **Memory is tight.** With both models loaded, the test laptop had about 2 GB of memory free and used 7.8 of 8 GB on the GPU.
- **Some outlines are weak,** mainly rice under dal and dishes with loose gravy.
- **SAM 3 has Meta's own licence.** It needs a legal review before any government rollout.

## Troubleshooting

| What you see | What to do |
|---|---|
| "Gemma is not running at ..." | Start Gemma (window 1), and check `GEMMA_URL` if you set it |
| "Gemma is still starting" | Wait until the health page above shows `ok` |
| "Gemma took too long to answer" | Close large programs and try again |
| `llama-server` stops or runs out of memory | Close large programs, or raise `--n-cpu-moe` to use less GPU memory |
| "The SAM 3 model could not be downloaded" | Check `HF_TOKEN` in `.env`, that access to facebook/sam3 is approved, and disk space. Then restart the app |
| No "Dish Masks" section | Install `requirements-sam3.txt`, then restart the app |
| Outlines take 20 seconds or more | Run `.\.venv\Scripts\python.exe -c "import torch; print(torch.cuda.is_available())"`. If it prints `False`, run setup step 3.1 again with `--force-reinstall` added |

## Tests and accuracy

Run the tests. They need neither Gemma nor SAM 3; a few are skipped if PyTorch is not installed.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-eval.txt
.\.venv\Scripts\python.exe -m pytest
```

Measured on 48 synthetic plates:

| Run | Plates fully right | Report |
|---|---|---|
| Gemma, saved run | 42 of 48 | `results/gemma/report.md` |
| Gemma, on the test laptop | 44 of 48 | Not saved here |
| Gemini, used earlier | 41 and 40 of 48 | `results/baseline`, `results/baseline-run2` |

To measure again, start Gemma and run the command below. The folder must hold `ImageList.xlsx` and the plate images,
which are not in this repository. Ask the project owner for them.

```powershell
.\.venv\Scripts\python.exe evaluate.py --data <folder> --out results/my-run
```

An interrupted run continues where it stopped. Add `--fresh` to start over.

## Files

| File | What it does |
|---|---|
| `app.py` | The page and the order of the steps |
| `photo_check.py`, `local_models/` | Blur and person checks on this computer |
| `models.py`, `prompts.py` | Questions to Gemma, and the dish list |
| `segmentation.py` | Dish outlines from SAM 3 |
| `scoring.py`, `ahp.py` | Plate score and its weights |
| `schools.py` | School list |
| `evaluate.py`, `dish_mapping.py` | Accuracy measurement |
| `tests/` | Automated tests |
