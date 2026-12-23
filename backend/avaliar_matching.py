"""Avaliação local com cenários fictícios: python avaliar_matching.py (sem IA ou banco)."""

from app.ai_matching import FUZZY_ALGO_VERSION, _match_fuzzy


# Competências, requisitos, pontuação de referência em pontos percentuais.
CENARIOS = [
    (["Python básico"], ["Python avançado"], 50),
    (["Python básico", "Pythonista"], ["Python avançado"], 50),
    (["Python básico", "Pythonscript"], ["Python avançado"], 50),
    (["Python básico", "Pythonaa"], ["Python avançado"], 50),
    (["Pythonaa"], ["Python"], 0),
    (["Python", "SQL"], ["Python", "SQL"], 100),
    (["React"], ["React Native"], 60),
    (["Java"], ["JavaScript"], 0),
    (["Py"], ["Python"], 100),
    (["Python"], ["Py", "Python", "SQL"], 50),
    (["Python básico"], ["Py básico", "Python avançado"], 50),
    (["Python básico", "Py"], ["Python avançado"], 50),
    (["Pythom"], ["Python"], 83.3),
    (["SQL"], ["PostgreSQL"], 65)
]


if __name__ == "__main__":
    erros = []
    print(f"Matching {FUZZY_ALGO_VERSION}: candidato -> vaga | observado / esperado")
    for aluno, vaga, esperado in CENARIOS:
        score = _match_fuzzy(aluno, vaga).score
        erros.append(abs(score - esperado))
        print(f"{', '.join(aluno)} -> {', '.join(vaga)} | {score:.1f} / {esperado:.1f}")
    print(f"Erro absoluto médio: {sum(erros) / len(erros):.2f} p.p.")
