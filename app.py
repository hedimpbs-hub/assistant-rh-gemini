import os
import json
import time
import pandas as pd
import gradio as gr
from google import genai

# 1. Connexion sécurisée à l'IA via la variable d'environnement de Render
API_KEY = os.environ.get('GEMINI_API_KEY')

if not API_KEY:
    raise ValueError("❌ Erreur : La variable d'environnement 'GEMINI_API_KEY' n'est pas configurée.")

client = genai.Client(api_key=API_KEY)

# 2. La fonction "Cerveau" de l'application
def analyser_les_cv_web(critere_rh, fichiers_recus):
    if not fichiers_recus or not critere_rh:
        return pd.DataFrame([{"Message": "Veuillez remplir le critère et ajouter des fichiers PDF."}]), None

    tous_les_resultats = []

    for fichier in fichiers_recus:
        chemin_temporaire = fichier.name
        nom_origine = os.path.basename(getattr(fichier, 'orig_name', chemin_temporaire))

        try:
            # Envoi direct du fichier à Gemini
            fichier_gemini = client.files.upload(file=chemin_temporaire)

            prompt = f"""
            Analyse le document PDF fourni par rapport au critère suivant : "{critere_rh}".
            Tu dois renvoyer UNIQUEMENT un objet JSON sous cette forme exacte, sans texte autour :
            {{
                "nom": "Nom et prénom du candidat trouvés dans le CV",
                "score": (un nombre entier entre 0 et 100),
                "justification": "une phrase courte expliquant la note"
            }}
            """

            response = client.models.generate_content(
                model='gemini-2.5-flash',
                contents=[fichier_gemini, prompt],
                config={'response_mime_type': 'application/json'}
            )

            donnees_candidat = json.loads(response.text)
            donnees_candidat["fichier_source"] = nom_origine
            tous_les_resultats.append(donnees_candidat)

            # Petite pause pour respecter les quotas de l'API
            time.sleep(2) 

        except Exception as e:
            print(f"❌ Erreur lors de l'analyse de {nom_origine}: {e}")

    if tous_les_resultats:
        df = pd.DataFrame(tous_les_resultats)
        df = df.sort_values(by="score", ascending=False)
        df = df[["score", "nom", "justification", "fichier_source"]]
        df.columns = ["Score /100", "Nom du Candidat", "Justification de l'IA", "Fichier PDF Source"]

        nom_fichier_excel = "classement_candidatures.xlsx"
        df.to_excel(nom_fichier_excel, index=False)

        return df, nom_fichier_excel

    return pd.DataFrame([{"Message": "Aucun CV n'a pu être analysé correctement."}]), None

# 3. Interface Graphique Gradio
with gr.Blocks(theme=gr.themes.Soft(), title="Tri de CV Intelligent") as appli_web:

    gr.Markdown("# 🏆 Assistant RH : Tri & Classement Automatique de CV")
    gr.Markdown("Saisissez le profil recherché, glissez vos CV au format PDF, et laissez l'IA s'occuper du reste.")

    with gr.Row():
        with gr.Column(scale=1):
            champ_critere = gr.Textbox(
                label="🎯 Profil recherché ou critères de sélection",
                placeholder="Ex: Développeur Python avec expérience en création de sites web...",
                lines=3
            )
            zone_fichiers = gr.File(
                label="📂 Déposez vos CV ici (PDF uniquement)",
                file_count="multiple",
                file_types=[".pdf"]
            )
            bouton_lancer = gr.Button("🚀 Lancer l'analyse du dossier", variant="primary")

        with gr.Column(scale=2):
            gr.Markdown("### 📊 Classement des Candidats en Temps Réel")
            composant_tableau = gr.Dataframe(label="Tableau des scores")
            composant_excel = gr.File(label="📥 Télécharger le rapport Excel officiel")

    bouton_lancer.click(
        fn=analyser_les_cv_web,
        inputs=[champ_critere, zone_fichiers],
        outputs=[composant_tableau, composant_excel]
    )

# Lancement de l'application adapté à Render
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 7860))
    # appli_web.launch(server_name="0.0.0.0", server_port=port, share=False)