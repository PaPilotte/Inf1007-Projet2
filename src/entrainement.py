"""Script d'entraînement : charge, explore, entraîne, évalue et sauvegarde."""

import os

import matplotlib
matplotlib.use("Agg")  # aucun affichage à l'écran : on enregistre les images
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split


from src.donnees import CHEMIN_NETTOYE, charger_donnees
from src.modele import CHEMIN_METADONNEES, CHEMIN_MODELE, DOSSIER_PROJET, Modele


DOSSIER_GRAPHIQUES = os.path.join(DOSSIER_PROJET, "graphiques")


def tracer_exploration(df: pd.DataFrame, chemin_image: str) -> None:
    """Enregistre un nuage de points HALF contre Finish Net, coloré par genre."""
    fig, ax = plt.subplots(figsize=(7, 5))
    for genre, couleur in [("M", "tab:blue"), ("F", "tab:orange")]:
        sous_df = df[df["M/F"] == genre]
        ax.scatter(sous_df["HALF"] / 60, sous_df["Finish Net"] / 60,
                   s=2, alpha=0.3, color=couleur, label=genre)
    ax.set_title("Temps final selon le temps au semi-marathon")
    ax.set_xlabel("Temps au HALF (minutes)")
    ax.set_ylabel("Temps final (minutes)")
    ax.legend(markerscale=5)
    fig.savefig(chemin_image, dpi=150, bbox_inches="tight")
    plt.close(fig)


def tracer_predit_vs_reel(y_reel: np.ndarray, y_predit: np.ndarray,
                          chemin_image: str) -> None:
    """Enregistre le graphique prédit contre réel (diagonale = prédiction parfaite)."""
    fig, ax = plt.subplots(figsize=(6, 6))
    ax.scatter(y_reel / 60, y_predit / 60, s=2, alpha=0.3, label="Coureurs (test)")
    limites = [np.min(y_reel) / 60, np.max(y_reel) / 60]
    ax.plot(limites, limites, color="red", label="Prédiction parfaite")
    ax.set_title("Temps prédit contre temps réel (jeu de test)")
    ax.set_xlabel("Temps réel (minutes)")
    ax.set_ylabel("Temps prédit (minutes)")
    ax.legend(markerscale=5)
    fig.savefig(chemin_image, dpi=150, bbox_inches="tight")
    plt.close(fig)


def afficher_resultats(resultats: dict) -> None:
    """Affiche les métriques en minutes, plus lisibles qu'en secondes."""
    print("\n=== RÉSULTATS (jeu de test) ===")
    print(f"MAE modèle             : {resultats['mae_modele'] / 60:.2f} min")
    print(f"MAE référence moyenne  : {resultats['mae_reference_moyenne'] / 60:.2f} min")
    print(f"MAE référence 2 x HALF : {resultats['mae_reference_naive'] / 60:.2f} min")
    print(f"R² modèle              : {resultats['r2_modele']:.4f}")



def comparer_modeles(df: pd.DataFrame) -> None:
    """Compare les régressions linéaires avec et sans âge et genre."""
    colonnes = ["Age", "M/F", "5K", "10K", "15K", "HALF"]
    X = df[colonnes]
    y = df["Finish Net"]
    # Same split as Modele (test_size=0.2, random_state=42) -> fair comparison
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )

    pipeline_avec = Modele._construire_pipeline()
    pipeline_sans = Modele._construire_pipeline()
    # No categorical column left to encode: remove the encoding step
    pipeline_sans.set_params(preparation__transformers=[])
    pipeline_avec.fit(X_train, y_train)
    colonnes_sans_age_genre = ["5K", "10K", "15K", "HALF"]
    pipeline_sans.fit(X_train[colonnes_sans_age_genre], y_train)

    predictions_avec = pipeline_avec.predict(X_test)
    predictions_sans = pipeline_sans.predict(X_test[colonnes_sans_age_genre])

    # Metrics converted from seconds to minutes (/ 60), except R² (no unit)
    resultats = {
        "Avec toutes les variables": {
            "R²": r2_score(y_test, predictions_avec),
            "MAE": mean_absolute_error(y_test, predictions_avec) / 60,
            "RMSE": np.sqrt(mean_squared_error(y_test, predictions_avec)) / 60,
        },
        "Sans Age et M/F": {
            "R²": r2_score(y_test, predictions_sans),
            "MAE": mean_absolute_error(y_test, predictions_sans) / 60,
            "RMSE": np.sqrt(mean_squared_error(y_test, predictions_sans)) / 60,
        },
    }

    print("\n=== COMPARAISON (jeu de test) ===")
    for nom, metriques in resultats.items():
        print(f"{nom:24s} : R²={metriques['R²']:.4f}, "
              f"MAE={metriques['MAE']:.2f} min, RMSE={metriques['RMSE']:.2f} min")

    # Plot 1: reuse the existing function -> same style as predit_vs_reel.png
    tracer_predit_vs_reel(
        y_test.to_numpy(), predictions_sans,
        os.path.join(DOSSIER_GRAPHIQUES, "predit_vs_reel_sans_age_et_sexe.png"),
    )

    # Plot 2: one panel per metric, values written above the bars
    noms_modeles = list(resultats)
    couleurs = ["tab:blue", "tab:orange"]
    fig, axes = plt.subplots(1, 3, figsize=(12, 4.5))
    for ax, metrique, unite in zip(axes, ["R²", "MAE", "RMSE"], ["", "minutes", "minutes"]):
        valeurs = [resultats[nom][metrique] for nom in noms_modeles]
        barres = ax.bar(noms_modeles, valeurs, color=couleurs, width=0.65)
        ax.set_title(metrique)
        if unite:
            ax.set_ylabel(unite)
        ax.tick_params(axis="x", labelrotation=18)
        ax.bar_label(barres, fmt="%.3f" if metrique == "R²" else "%.2f", padding=3)
        ax.margins(y=0.15)
    fig.suptitle("Comparaison des modèles avec et sans Age et M/F")
    fig.tight_layout()
    fig.savefig(os.path.join(DOSSIER_GRAPHIQUES, "comparaison_avec_sans_age_sexe.png"),
                dpi=150, bbox_inches="tight")
    plt.close(fig)



def main() -> None:
    """Pipeline complet d'entraînement."""
    df = charger_donnees(CHEMIN_NETTOYE)
    os.makedirs(DOSSIER_GRAPHIQUES, exist_ok=True)

    tracer_exploration(df, os.path.join(DOSSIER_GRAPHIQUES, "exploration.png"))

    modele = Modele()
    resultats = modele.entrainer(df)
    afficher_resultats(resultats)

    y_test, predictions = modele.donnees_test()
    tracer_predit_vs_reel(y_test, predictions,
                          os.path.join(DOSSIER_GRAPHIQUES, "predit_vs_reel.png"))

    comparer_modeles(df)

    modele.sauvegarder(CHEMIN_MODELE, CHEMIN_METADONNEES, df)
    print(f"\nModèle sauvegardé : {CHEMIN_MODELE}")
    print(f"Métadonnées       : {CHEMIN_METADONNEES}")


if __name__ == "__main__":
    main()