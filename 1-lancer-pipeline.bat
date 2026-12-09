@echo off
REM Etape 1 : blocs 0 a H (pipeline, MLflow, DVC, FLAML, registre, Prefect, SHAP, tests)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0etape1-pipeline.ps1"
