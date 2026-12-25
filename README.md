# 🎮 SpecBuddy: Can your PC run that game?

SpecBuddy is a text-based chatbot for PC gamers. Enter your CPU, GPU and RAM once, then ask about a game in plain English. You get a verdict, the weakest part of your PC and, if you ask, an upgrade tip.

Built as a Human Computer Interaction (HCI) Lab semester project at Bahria University, Islamabad.

## ✨ Features
- **Clear verdicts:** Runs well, Runs on low settings, or Below minimum
- **FPS estimates** for 24 benchmarked games at 1080p
- **Steam requirement check** for other games
- **Upgrade advice** and similar game suggestions
- **Forgiving input:** "Did you mean?" for typos, Undo for PC changes, and a handoff card when the bot is stuck
- Light and dark themes, clickable suggestion chips, and a robot buddy

## 🧠 How it works
1. A **Logistic Regression** classifier detects what you are asking. Below 40% confidence, it asks you to clarify.
2. For benchmarked games, a **Gradient Boosting** model predicts FPS from PassMark CPU/GPU scores, game and quality setting.
   - 60+ FPS: Runs well
   - 30–59 FPS: Runs on low settings
   - Under 30 FPS: Below minimum
3. Other games are compared against their Steam requirements.
4. Too little RAM always means Below minimum.

## 📊 Results
| Test | Result |
|---|---|
| FPS error, new GPU on a known game | 8.05 FPS (MAE) |
| Predictions within 15%, new GPU on a known game | 90.7% |
| Intent accuracy, 64 unseen sentences | 93.8% (89.1% with the 0.40 fallback) |

**Limitation:** for games the model has never seen, the FPS error rises to 36.11 FPS. SpecBuddy uses the Steam rule check for those instead.

## 🛠️ Tech stack
Python, FastAPI, scikit-learn, pandas, SQLite, HTML/CSS/JavaScript, Steam Store API, pytest, Figma, Blender

## 🚀 Run locally (Windows)
```bash
git clone https://github.com/AbdullahK29/specbuddy.git
cd specbuddy
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn api.main:app --reload
```
Open http://127.0.0.1:8000 in your browser.

Run the tests with `pytest`.

The saved models need scikit-learn 1.7.2. With another version, retrain them:
```bash
python ml/train_fps_models.py
python ml/train_intent_model.py
```

## 📚 Data sources
- [Steam Dataset 2025](https://zenodo.org) (D. Fountain)
- [OpenML fps_benchmark](https://www.openml.org) (dataset 44992)
- CPU/GPU benchmark compilations by alanjo (Kaggle) and [PassMark](https://www.cpubenchmark.net)

## 👥 Team
Fazal Ud Deen Hashmi · Muhammad Shamyl · Abdullah Khan · Usman Nazir · Saim Chughtai

Lab Instructor: Maham Shuja
