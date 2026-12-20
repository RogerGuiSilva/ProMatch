from app.database import Base, engine, SessionLocal
from app import models, auth
from app.crud_helpers import get_or_create_skill

EMAIL_EMPRESA = "techcorp@exemplo.com"
SENHA_EMPRESA = "techcorp123"
NOME_EMPRESA = "TechCorp"

VAGAS = [
    {
        "titulo": "Estágio em Desenvolvimento de Software",
        "descricao": "Vaga de estágio para quem está começando na programação.",
        "cidade": "São Paulo",
        "modalidade": "Híbrido",
        "tipo_contratacao": "Estágio",
        "beneficios": "Vale-transporte, vale-refeição, bolsa auxílio.",
        "competencias": [
            "Programação", "Lógica de Programação", "Git", "HTML5", "CSS",
            "JavaScript", "Inglês", "Resolução de Problemas", "Trabalho em Equipe",
        ],
    },
    {
        "titulo": "Desenvolvedor Full Stack",
        "descricao": "Atuação em produtos web ponta a ponta, do banco de dados à interface.",
        "cidade": "São Paulo",
        "modalidade": "Remoto",
        "tipo_contratacao": "CLT",
        "beneficios": "Vale-refeição, plano de saúde, plano odontológico, home office.",
        "competencias": [
            "JavaScript", "TypeScript", "React", "Node.js", "HTML5", "CSS",
            "Git", "SQL", "PostgreSQL", "CI/CD (Integração e Entrega Contínuas)", "Clean Code",
        ],
    },
    {
        "titulo": "Desenvolvedor Back-end (Python)",
        "descricao": "Construção e manutenção de APIs e serviços em Python.",
        "cidade": "Campinas",
        "modalidade": "Híbrido",
        "tipo_contratacao": "CLT",
        "beneficios": "Vale-refeição, plano de saúde, gympass.",
        "competencias": [
            "Python", "FastAPI", "Django REST Framework", "PostgreSQL", "Docker",
            "SQL", "Arquitetura de Software", "Testes de Software",
        ],
    },
    {
        "titulo": "Desenvolvedor Front-end",
        "descricao": "Construção de interfaces modernas e acessíveis.",
        "cidade": "São Paulo",
        "modalidade": "Remoto",
        "tipo_contratacao": "PJ",
        "beneficios": "Contrato flexível, horário flexível.",
        "competencias": [
            "HTML5", "CSS", "JavaScript", "TypeScript", "React", "Next.js",
            "Tailwind CSS", "Figma", "Design de Interface do Usuário (UI)", "Acessibilidade Web (W3C)",
        ],
    },
    {
        "titulo": "Engenheiro de Software",
        "descricao": "Responsável por arquitetura e qualidade técnica de sistemas críticos.",
        "cidade": "São Paulo",
        "modalidade": "Presencial",
        "tipo_contratacao": "CLT",
        "beneficios": "Vale-refeição, plano de saúde, plano odontológico, previdência privada.",
        "competencias": [
            "Arquitetura de Software", "Design Patterns", "Princípios SOLID",
            "Microsserviços", "Docker", "Kubernetes", "CI/CD (Integração e Entrega Contínuas)",
            "Git", "Estruturas de Dados",
        ],
    },
    {
        "titulo": "Engenheiro de Machine Learning / IA",
        "descricao": "Desenvolvimento de modelos de machine learning para produtos de dados.",
        "cidade": "São Paulo",
        "modalidade": "Remoto",
        "tipo_contratacao": "PJ",
        "beneficios": "Contrato flexível, orçamento para cursos.",
        "competencias": [
            "Python", "Aprendizado de Máquina (Machine Learning)", "Aprendizagem Profunda (Deep Learning)",
            "Processamento de Linguagem Natural (PLN)", "MLOps",
            "Microsoft Azure Machine Learning", "Matemática Aplicada",
        ],
    },
    {
        "titulo": "Analista de Sistemas",
        "descricao": "Levantamento de requisitos e suporte a sistemas internos.",
        "cidade": "São Paulo",
        "modalidade": "Presencial",
        "tipo_contratacao": "CLT",
        "beneficios": "Vale-transporte, vale-refeição, plano de saúde.",
        "competencias": [
            "SQL", "Modelagem e Gerenciamento de Banco de Dados", "Microsoft Excel",
            "Power BI", "Resolução de Problemas", "Comunicação", "Levantamento de requisitos",
        ],
    },
    {
        "titulo": "Analista de Suporte de TI",
        "descricao": "Suporte técnico a usuários e infraestrutura local.",
        "cidade": "Osasco",
        "modalidade": "Presencial",
        "tipo_contratacao": "CLT",
        "beneficios": "Vale-transporte, vale-refeição.",
        "competencias": [
            "Suporte de Hardware de TI", "Diagnóstico de Hardware", "Redes de Computadores",
            "Redes LAN/WAN", "Sistemas Operacionais", "Microsoft Windows", "Tecnologia da Informação (TI)",
        ],
    },
    {
        "titulo": "Desenvolvedor DevOps",
        "descricao": "Automação de infraestrutura e pipelines de entrega contínua.",
        "cidade": "São Paulo",
        "modalidade": "Híbrido",
        "tipo_contratacao": "PJ",
        "beneficios": "Contrato flexível, orçamento para certificações.",
        "competencias": [
            "Docker", "Kubernetes", "CI/CD (Integração e Entrega Contínuas)", "Azure DevOps",
            "Terraform", "Git", "Segurança da Informação",
        ],
    },
    {
        "titulo": "Analista de Dados / BI",
        "descricao": "Construção de dashboards e análises pra apoiar decisões de negócio.",
        "cidade": "São Paulo",
        "modalidade": "Remoto",
        "tipo_contratacao": "CLT",
        "beneficios": "Vale-refeição, plano de saúde, home office.",
        "competencias": [
            "SQL", "Microsoft Power BI", "Python", "Modelagem e Gerenciamento de Banco de Dados",
            "Comunicação", "Resolução de Problemas",
        ],
    },
]


def seed():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        empresa_user = db.query(models.User).filter_by(email=EMAIL_EMPRESA).first()
        if empresa_user:
            empresa_perfil = empresa_user.company_profile
            print(f"Reaproveitando empresa existente: {empresa_perfil.nome_empresa} ({EMAIL_EMPRESA})")
        else:
            empresa_user = models.User(
                email=EMAIL_EMPRESA,
                hashed_password=auth.hash_password(SENHA_EMPRESA),
                role=models.RoleEnum.company,
            )
            db.add(empresa_user)
            db.flush()
            empresa_perfil = models.CompanyProfile(
                user_id=empresa_user.id,
                nome_empresa=NOME_EMPRESA,
                descricao="Empresa de tecnologia (dados de demonstração).",
            )
            db.add(empresa_perfil)
            db.flush()
            print(f"Empresa criada: {NOME_EMPRESA} ({EMAIL_EMPRESA} / {SENHA_EMPRESA})")

        titulos_existentes = {j.titulo for j in empresa_perfil.jobs}

        for vaga in VAGAS:
            if vaga["titulo"] in titulos_existentes:
                print(f"Já existe, pulando: {vaga['titulo']}")
                continue

            job = models.Job(
                company_id=empresa_perfil.id,
                titulo=vaga["titulo"],
                descricao=vaga["descricao"],
                cidade=vaga["cidade"],
                modalidade=vaga["modalidade"],
                tipo_contratacao=vaga["tipo_contratacao"],
                beneficios=vaga["beneficios"],
            )
            db.add(job)
            db.flush()

            for nome_skill in vaga["competencias"]:
                skill = get_or_create_skill(db, nome_skill)
                db.add(models.JobSkill(job_id=job.id, skill_id=skill.id))

            print(f"Vaga criada: {vaga['titulo']} ({vaga['modalidade']} / {vaga['tipo_contratacao']})")

        db.commit()
        print("Seed concluído.")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
