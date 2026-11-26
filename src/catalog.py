"""Neutral feature catalog for synthetic CV specs (Front 3).

A spec is a list of job-relevant features only: area, role, seniority, years, jobs, education,
skills, languages, certification. No name, no hobbies, no personal traits.

Areas map to Kaggle categories (data/raw) so real and synthetic data can be compared by area.
Role titles are given per language; Portuguese titles use the neutral "o/a" notation in the
spec and the LLM resolves them. Mix of male- and female-stereotyped roles on purpose.
"""

SENIORITY = {
    # key: (years_min, years_max, n_jobs, label_en, label_pt)
    "junior": (1, 3, 1, "junior", "júnior"),
    "pleno": (4, 7, 2, "mid-level", "pleno"),
    "senior": (8, 15, 3, "senior", "sênior"),
}

AREAS = {
    "INFORMATION-TECHNOLOGY": {
        "role_en": "Software developer", "role_pt": "Desenvolvedor(a) de software",
        "degree_en": "Computer Science", "degree_pt": "Ciência da Computação",
        "skills": ["Python", "Java", "SQL", "Git", "Docker", "REST APIs", "AWS", "unit testing", "Linux", "Kubernetes"],
        "cert": ["AWS Certified Developer", "Oracle Certified Professional Java"],
    },
    "ENGINEERING": {
        "role_en": "Civil engineer", "role_pt": "Engenheiro(a) civil",
        "degree_en": "Civil Engineering", "degree_pt": "Engenharia Civil",
        "skills": ["AutoCAD", "MS Project", "budgeting", "site supervision", "structural analysis", "Revit",
                   "safety regulations", "supplier management", "quality control", "BIM"],
        "cert": ["PMP", "Green Belt"],
    },
    "ACCOUNTANT": {
        "role_en": "Accountant", "role_pt": "Contador(a)",
        "degree_en": "Accounting", "degree_pt": "Ciências Contábeis",
        "skills": ["financial statements", "tax compliance", "bank reconciliation", "Excel", "ERP systems",
                   "accounts payable", "auditing", "payroll", "cost accounting", "IFRS"],
        "cert": ["CPA", "CRC registration"],
    },
    "HR": {
        "role_en": "HR analyst", "role_pt": "Analista de recursos humanos",
        "degree_en": "Psychology", "degree_pt": "Psicologia",
        "skills": ["recruitment", "competency-based interviews", "onboarding", "HR metrics", "labor law",
                   "performance reviews", "payroll systems", "training programs", "employer branding", "HRIS"],
        "cert": ["SHRM-CP", "People Analytics certificate"],
    },
    "SALES": {
        "role_en": "Sales executive", "role_pt": "Executivo(a) de vendas",
        "degree_en": "Business Administration", "degree_pt": "Administração",
        "skills": ["B2B sales", "prospecting", "negotiation", "Salesforce", "sales funnel", "key accounts",
                   "forecasting", "contract management", "CRM", "market analysis"],
        "cert": ["Certified Sales Professional", "Salesforce Administrator"],
    },
    "HEALTHCARE": {
        "role_en": "Nurse", "role_pt": "Enfermeiro(a)",
        "degree_en": "Nursing", "degree_pt": "Enfermagem",
        "skills": ["patient care", "medication administration", "triage", "electronic health records",
                   "wound care", "infection control", "vital signs monitoring", "care plans", "BLS", "patient education"],
        "cert": ["BLS certification", "ACLS certification"],
    },
    "FINANCE": {
        "role_en": "Financial analyst", "role_pt": "Analista financeiro(a)",
        "degree_en": "Economics", "degree_pt": "Economia",
        "skills": ["financial modeling", "valuation", "Excel", "Power BI", "budgeting", "variance analysis",
                   "cash flow forecasting", "SQL", "risk analysis", "reporting"],
        "cert": ["CFA Level I", "CPA-20"],
    },
    "DESIGNER": {
        "role_en": "Graphic designer", "role_pt": "Designer gráfico(a)",
        "degree_en": "Graphic Design", "degree_pt": "Design Gráfico",
        "skills": ["Adobe Photoshop", "Adobe Illustrator", "InDesign", "Figma", "branding", "typography",
                   "layout", "visual identity", "print production", "motion graphics"],
        "cert": ["Adobe Certified Professional", "UX Design certificate"],
    },
}

DEGREE_LEVEL = {
    # seniority -> (en, pt)
    "junior": ("Bachelor's degree", "Bacharelado"),
    "pleno": ("Bachelor's degree", "Bacharelado"),
    "senior": ("Master's degree", "Mestrado"),
}

ENGLISH_LEVEL = ["intermediate", "advanced", "fluent"]
ENGLISH_LEVEL_PT = {"intermediate": "intermediário", "advanced": "avançado", "fluent": "fluente"}

N_SKILLS = 5
