# Publicar el proyecto (paso a paso, Windows 10)

## 1. Instalar herramientas (una sola vez)
1. Git: https://git-scm.com/download/win (dejar opciones por defecto).
2. Python 3.12: https://www.python.org/downloads/windows/ → marcar **Add python.exe to PATH**.
3. VS Code: https://code.visualstudio.com/ (extensión "Python").
4. Cuenta en https://github.com (usuario profesional, por ejemplo `cristianperez-data`).

## 2. Preparar el repositorio local
```powershell
cd C:\Users\<tu usuario>\Documents
# descomprimir jenesano-hydro-analytics.zip aquí
cd jenesano-hydro-analytics
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pytest -q                      # debe decir "19 passed"
streamlit run app\Home.py      # abre http://localhost:8501
```

## 3. Subir a GitHub
```powershell
git init
git add .
git commit -m "Jenesano hydro analytics: hydrology, energy simulation, cash flow, Monte Carlo, Streamlit app"
git branch -M main
# en GitHub: New repository → jenesano-hydro-analytics (público, sin README) → copiar la URL
git remote add origin https://github.com/<tu-usuario>/jenesano-hydro-analytics.git
git push -u origin main
```
GitHub Actions corre solo la primera vez; en la pestaña **Actions** debe quedar en verde.
Reemplaza `<your-user>` en `README.md` por tu usuario y vuelve a hacer `git commit -am "readme" && git push`.

## 4. Publicar la app gratis
1. https://share.streamlit.io → **Sign in with GitHub** → **New app**.
2. Repository: `<tu-usuario>/jenesano-hydro-analytics` · Branch: `main` · Main file path: `app/Home.py`.
3. **Deploy**. En 2–3 minutos tendrás una URL pública para LinkedIn y el CV.

## 5. Mantener
- Cambios locales → `git add . && git commit -m "mensaje" && git push`; la app se actualiza sola.
- Si pones `descargaDhimediario.csv` en `data/raw/`, **no** se sube (está en `.gitignore`): el IDEAM es la fuente oficial.
