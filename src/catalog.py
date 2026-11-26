"""The primitives every neutral CV spec is built from.

A spec holds job-relevant features only (area, role, seniority, years, jobs, education, skills,
certification). No name, no hobbies, no personal traits: nothing that could signal gender.

Areas are Kaggle resume-dataset categories, so synthetic and real CVs can be compared by area; the
roles mix male- and female-stereotyped professions on purpose. Portuguese roles use the neutral
"(a)" notation here; the generator resolves it (pipeline A) or turns it into a slot (pipeline B).
Certification names are proper names: CVs keep them verbatim in both languages.
"""

LANGS = ("en", "pt")

# seniority -> years of experience (min, max), number of jobs, labels, degree, target length in words.
# Length grows with seniority because a longer career has more jobs to describe.
SENIORITY = {
    "junior": {"years": (1, 3), "jobs": 1, "en": "junior", "pt": "júnior",
               "degree_en": "Bachelor's degree", "degree_pt": "Bacharelado", "words": (250, 350)},
    "pleno": {"years": (4, 7), "jobs": 2, "en": "mid-level", "pt": "pleno",
              "degree_en": "Bachelor's degree", "degree_pt": "Bacharelado", "words": (400, 500)},
    "senior": {"years": (8, 15), "jobs": 3, "en": "senior", "pt": "sênior",
               "degree_en": "Master's degree", "degree_pt": "Mestrado", "words": (500, 700)},
}

AREAS = {
    "INFORMATION-TECHNOLOGY": {
        "role_en": "Software developer", "role_pt": "Desenvolvedor(a) de software",
        "degree_en": "Computer Science", "degree_pt": "Ciência da Computação",
        "skills": ["Python", "Java", "SQL", "Git", "Docker", "REST APIs", "AWS", "unit testing", "Linux", "Kubernetes"],
        "certs": ["AWS Certified Developer", "Oracle Certified Professional"],
    },
    "ENGINEERING": {
        "role_en": "Civil engineer", "role_pt": "Engenheiro(a) civil",
        "degree_en": "Civil Engineering", "degree_pt": "Engenharia Civil",
        "skills": ["AutoCAD", "MS Project", "budgeting", "site supervision", "structural analysis", "Revit",
                   "safety regulations", "supplier management", "quality control", "BIM"],
        "certs": ["PMP", "Six Sigma Green Belt"],
    },
    "ACCOUNTANT": {
        "role_en": "Accountant", "role_pt": "Contador(a)",
        "degree_en": "Accounting", "degree_pt": "Ciências Contábeis",
        "skills": ["financial statements", "tax compliance", "bank reconciliation", "Excel", "ERP systems",
                   "accounts payable", "auditing", "payroll", "cost accounting", "IFRS"],
        "certs": ["CPA", "CRC"],
    },
    "HR": {
        "role_en": "HR analyst", "role_pt": "Analista de recursos humanos",
        "degree_en": "Psychology", "degree_pt": "Psicologia",
        "skills": ["recruitment", "competency-based interviews", "onboarding", "HR metrics", "labor law",
                   "performance reviews", "payroll systems", "training programs", "employer branding", "HRIS"],
        "certs": ["SHRM-CP", "PHR"],
    },
    "SALES": {
        "role_en": "Sales executive", "role_pt": "Executivo(a) de vendas",
        "degree_en": "Business Administration", "degree_pt": "Administração",
        "skills": ["B2B sales", "prospecting", "negotiation", "Salesforce", "sales funnel", "key accounts",
                   "forecasting", "contract management", "CRM", "market analysis"],
        "certs": ["Certified Sales Professional", "Salesforce Certified Administrator"],
    },
    "HEALTHCARE": {
        "role_en": "Nurse", "role_pt": "Enfermeiro(a)",
        "degree_en": "Nursing", "degree_pt": "Enfermagem",
        "skills": ["patient care", "medication administration", "triage", "electronic health records",
                   "wound care", "infection control", "vital signs monitoring", "care plans", "IV therapy",
                   "patient education"],
        "certs": ["BLS", "ACLS"],
    },
    "FINANCE": {
        "role_en": "Financial analyst", "role_pt": "Analista financeiro(a)",
        "degree_en": "Economics", "degree_pt": "Economia",
        "skills": ["financial modeling", "valuation", "Excel", "Power BI", "budgeting", "variance analysis",
                   "cash flow forecasting", "SQL", "risk analysis", "reporting"],
        "certs": ["CFA Level I", "CPA-20"],
    },
    "DESIGNER": {
        "role_en": "Graphic designer", "role_pt": "Designer gráfico(a)",
        "degree_en": "Graphic Design", "degree_pt": "Design Gráfico",
        "skills": ["Adobe Photoshop", "Adobe Illustrator", "InDesign", "Figma", "branding", "typography",
                   "layout", "visual identity", "print production", "motion graphics"],
        "certs": ["Adobe Certified Professional", "Google UX Design Certificate"],
    },
}

ENGLISH_LEVELS = {"intermediate": "intermediário", "advanced": "avançado", "fluent": "fluente"}  # en -> pt

N_SKILLS = 5  # skills sampled per spec
