from typing import Dict, List, Set
from sqlalchemy.orm import Session

from app.models import RoleSkillCatalog

DATA_ANALYST_TITLES: List[str] = [
    "Data Analyst",
    "Junior Data Analyst",
    "Senior Data Analyst",
    "Business Intelligence Analyst",
    "Power BI Developer",
    "Tableau Developer",
    "SQL Developer",
    "MIS Analyst",
    "Reporting Analyst",
    "Business Analyst",
    "Analytics Engineer",
    "Excel Analyst",
]

DATA_ANALYST_SKILLS: List[str] = [
    "SQL",
    "Advanced Excel",
    "Power BI",
    "DAX",
    "Power Query",
    "Tableau",
    "Python",
    "Pandas",
    "NumPy",
    "Statistics",
    "Data Visualisation",
    "ETL",
    "PostgreSQL",
    "MySQL",
]

DATA_ENGINEER_TITLES: List[str] = [
    "Data Engineer",
    "Junior Data Engineer",
    "Senior Data Engineer",
    "Azure Data Engineer",
    "PySpark Developer",
    "Spark Developer",
    "ETL Developer",
    "Big Data Engineer",
    "Cloud Data Engineer",
    "Databricks Developer",
    "Python Data Engineer",
    "SQL Data Engineer",
    "Analytics Engineer",
]

DATA_ENGINEER_SKILLS: List[str] = [
    "Python",
    "SQL",
    "Apache Spark",
    "PySpark",
    "Azure Data Factory",
    "Azure Databricks",
    "Microsoft Fabric",
    "Apache Airflow",
    "Kafka",
    "Snowflake",
    "AWS",
    "Azure",
    "GCP",
    "ETL/ELT",
    "Data Warehousing",
    "Delta Lake",
    "Hadoop",
]

SKILL_ALIASES: Dict[str, str] = {
    "sql": "SQL",
    "t-sql": "SQL",
    "pl/sql": "SQL",
    "excel": "Advanced Excel",
    "advanced excel": "Advanced Excel",
    "ms excel": "Advanced Excel",
    "powerbi": "Power BI",
    "power bi": "Power BI",
    "dax": "DAX",
    "power query": "Power Query",
    "tableau": "Tableau",
    "python": "Python",
    "pandas": "Pandas",
    "numpy": "NumPy",
    "statistics": "Statistics",
    "stats": "Statistics",
    "data visualization": "Data Visualisation",
    "data visualisation": "Data Visualisation",
    "etl": "ETL",
    "elt": "ETL/ELT",
    "etl/elt": "ETL/ELT",
    "postgresql": "PostgreSQL",
    "postgres": "PostgreSQL",
    "mysql": "MySQL",
    "spark": "Apache Spark",
    "apache spark": "Apache Spark",
    "pyspark": "PySpark",
    "adf": "Azure Data Factory",
    "azure data factory": "Azure Data Factory",
    "databricks": "Azure Databricks",
    "azure databricks": "Azure Databricks",
    "fabric": "Microsoft Fabric",
    "microsoft fabric": "Microsoft Fabric",
    "airflow": "Apache Airflow",
    "apache airflow": "Apache Airflow",
    "kafka": "Kafka",
    "apache kafka": "Kafka",
    "snowflake": "Snowflake",
    "aws": "AWS",
    "amazon web services": "AWS",
    "azure": "Azure",
    "microsoft azure": "Azure",
    "gcp": "GCP",
    "google cloud": "GCP",
    "data warehousing": "Data Warehousing",
    "data warehouse": "Data Warehousing",
    "delta lake": "Delta Lake",
    "hadoop": "Hadoop",
    "hive": "Hadoop",
    "git": "Git",
    "docker": "Docker",
    "dbt": "dbt",
    "looker": "Looker",
    "redshift": "AWS Redshift",
    "bigquery": "BigQuery",
    "synapse": "Azure Synapse",
}


def normalize_skill(skill: str) -> str:
    cleaned = skill.strip()
    if not cleaned:
        return ""
    return SKILL_ALIASES.get(cleaned.lower(), cleaned)


def normalize_skills_list(skills: List[str]) -> List[str]:
    seen: Set[str] = set()
    result: List[str] = []
    for s in skills or []:
        norm = normalize_skill(s)
        if norm and norm.lower() not in seen:
            seen.add(norm.lower())
            result.append(norm)
    return result


def get_full_catalog(db: Session) -> Dict[str, Dict[str, List[str]]]:
    da_titles = list(DATA_ANALYST_TITLES)
    da_skills = list(DATA_ANALYST_SKILLS)
    de_titles = list(DATA_ENGINEER_TITLES)
    de_skills = list(DATA_ENGINEER_SKILLS)

    custom_items = db.query(RoleSkillCatalog).all()
    for item in custom_items:
        if item.category == "Data Analyst":
            target = da_titles if item.item_type == "role" else da_skills
        elif item.category == "Data Engineer":
            target = de_titles if item.item_type == "role" else de_skills
        else:
            continue
        if item.name not in target:
            target.append(item.name)

    return {
        "Data Analyst": {"titles": da_titles, "skills": da_skills},
        "Data Engineer": {"titles": de_titles, "skills": de_skills},
    }
