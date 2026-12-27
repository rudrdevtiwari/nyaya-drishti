import sys
import gradio as gr
from src.inference import NyayaDrishtiEngine

engine = NyayaDrishtiEngine()


def predict_legal_case(case_text: str):
    if not case_text or len(case_text.strip()) < 20:
        return (
            "Please provide sufficient case fact details (at least 20 characters).",
            "N/A",
            "N/A",
            "N/A",
            "N/A"
        )

    res = engine.predict(case_text.strip(), top_k_retrieval=3)
    mode_badge = "Neural MultiTaskInLegalBERT" if res["inference_mode"] == "neural_multitask" else "Semantic Legal Fallback"
    outcome_str = (
        f"{res['outcome']} (Confidence: {res['outcome_confidence'] * 100:.1f}% | Mode: {mode_badge})\n"
        f"{res.get('conclusion_rationale', '')}"
    )

    sections_str = ", ".join([f"{s['code']} ({s['title']})" for s in res["sections"]]) or "None detected"
    punishment_str = f"{res['punishment_label']} (Severity {res['severity_level']}/4)"

    if res["rationales"]:
        rationale_output = "\n\n".join(
            [f"[{r['rank']}] (+{r['importance_score'] * 100:.0f}% impact) \"{r['sentence']}\"" for r in res["rationales"]]
        )
    else:
        rationale_output = "No distinct fact sentences found."

    if res["similar_cases"]:
        retrieval_lines = []
        for i, c in enumerate(res["similar_cases"], 1):
            verdict_tag = "Dismissed" if c["outcome"] == 0 else "Allowed"
            retrieval_lines.append(
                f"#{i} {c['title']} ({c['court']}, {c['year']}) - Score: {c['score']} [{verdict_tag}]\n"
                f"   Sections: {', '.join(c['sections'])}\n"
                f"   Summary: {c['facts_snippet']}"
            )
        retrieval_output = "\n\n".join(retrieval_lines)
    else:
        retrieval_output = "Precedent corpus is empty."

    return outcome_str, sections_str, punishment_str, rationale_output, retrieval_output


theme = gr.themes.Soft(
    primary_hue="blue",
    secondary_hue="slate",
)

with gr.Blocks(theme=theme, title="Nyaya Drishti | Indian Legal Judgment Prediction & Precedent Finder") as demo:
    gr.Markdown("# ⚖️ Nyaya Drishti: Multi-Task Legal Judgment Prediction for Indian Courts")
    gr.Markdown(
        "**Nyaya Drishti** is a Multi-Task Deep Learning system powered by **InLegalBERT** to analyze criminal case facts, "
        "predict court outcomes, applicable Indian Penal Code (IPC) sections, punishment duration, "
        "extract sentence rationales, and retrieve past Supreme Court precedent judgments."
    )

    with gr.Row():
        with gr.Column(scale=5):
            input_text = gr.Textbox(
                lines=12,
                label="Case Facts",
                placeholder="Paste the factual narrative of the criminal case here (prosecution case, witness statements, medical evidence)..."
            )
            with gr.Row():
                submit_btn = gr.Button("Analyze Case", variant="primary")
                clear_btn = gr.Button("Clear")

            gr.Examples(
                examples=[
                    ["The prosecution alleged that the accused armed with an iron rod struck the deceased on the head during a quarrel over irrigation land. Medical officer noted skull fractures causing death. Eye witnesses PW-1 and PW-2 identified the accused."],
                    ["The complainant stated that the appellant sold agricultural land with forged title documents, collecting advance money despite the land being mortgaged to a bank. The appellant claimed it was a civil contract breach."]
                ],
                inputs=input_text
            )

        with gr.Column(scale=5):
            out_result = gr.Textbox(lines=3, label="1. Predicted Court Outcome & Judicial Rationale", interactive=False)
            with gr.Row():
                sec_result = gr.Textbox(label="2. Applicable Penal Code Sections", interactive=False)
                pun_result = gr.Textbox(label="3. Punishment Bucket", interactive=False)
            exp_result = gr.Textbox(lines=5, label="4. Key Sentences Driving Prediction (Rationale)", interactive=False)
            ret_result = gr.Textbox(lines=6, label="5. Top-3 Similar Supreme Court Precedents", interactive=False)

    submit_btn.click(
        fn=predict_legal_case,
        inputs=input_text,
        outputs=[out_result, sec_result, pun_result, exp_result, ret_result]
    )
    clear_btn.click(lambda: ("", "", "", "", "", ""), outputs=[input_text, out_result, sec_result, pun_result, exp_result, ret_result])

    gr.Markdown("---")
    gr.Markdown(
        "> ⚠️ **Ethical Disclaimer & Academic Notice:** This system is an educational NLP research prototype. "
        "It does **not** provide legal advice, nor should it be utilized for judicial sentencing or legal decision-making."
    )

if __name__ == "__main__":
    share_flag = "--share" in sys.argv
    demo.launch(server_name="127.0.0.1", server_port=7860, share=share_flag)
