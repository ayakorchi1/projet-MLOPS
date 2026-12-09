"""Orchestration Prefect : données -> pipeline DVC -> règle de qualité -> promotion -> explications.

    prefect server start          # terminal 1 (interface http://127.0.0.1:4200)
    python flows/pipeline.py      # terminal 2 : lance une fois puis planifie chaque lundi à 6 h
    python flows/pipeline.py --une-fois   # un seul passage, sans planification
"""
import subprocess
import sys
from pathlib import Path

from prefect import flow, get_run_logger, task


@task
def verifier_donnees():
    for f in ["data/raw/ecoles.xlsx", "data/raw/hcp_rgph2024.xlsx"]:
        if not Path(f).exists():
            raise FileNotFoundError(f"{f} absent : lancer `dvc pull`")
    get_run_logger().info("Données brutes présentes")


@task(retries=2, retry_delay_seconds=10)
def reproduire():
    subprocess.run(["dvc", "repro"], check=True)


@task
def controler_qualite():
    resultat = subprocess.run([sys.executable, "verifier_qualite.py"], capture_output=True, text=True)
    get_run_logger().info(resultat.stdout.strip())
    if resultat.returncode != 0:
        raise ValueError(resultat.stdout.strip())   # le flow s'arrête : rien n'est promu


@task
def promouvoir():
    subprocess.run([sys.executable, "src/promouvoir.py"], check=True)


@task
def expliquer():
    subprocess.run([sys.executable, "src/expliquer.py"], check=True)


@flow(name="pipeline-ecoles-rural")
def pipeline():
    verifier_donnees()
    reproduire()
    controler_qualite()
    promouvoir()
    expliquer()


if __name__ == "__main__":
    if "--une-fois" in sys.argv:
        pipeline()
    else:
        pipeline.serve(name="hebdomadaire", cron="0 6 * * 1")   # chaque lundi à 6 h
