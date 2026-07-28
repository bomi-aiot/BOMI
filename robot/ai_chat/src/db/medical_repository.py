# robot/ai_chat/src/db/medical_repository.py
"""
DB 조회 전담 모듈.
로컬 테스트: springboot_local DB의 hospital/pharmacy/drug_permit 테이블 사용.
EC2 이전 시 DATABASE_URL만 바꾸면 됨 (쿼리/컬럼명은 백엔드와 스키마 확정 필요).
"""
import os
import psycopg2
import psycopg2.extras
from dotenv import load_dotenv
from db.ssh_tunnel import get_local_port

load_dotenv()


DB_NAME = os.getenv("DB_NAME")
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")


def _get_conn():
    port = get_local_port()
    return psycopg2.connect(
        host="localhost",
        port=port,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
        client_encoding="utf-8",
    )


def find_hospitals(name=None, region=None, department=None, limit=5):
    """
    department: 실제로는 hospital 테이블에 진료과 컬럼이 없어서
    cl_cd_nm(종별 코드명, 예: 종합병원/의원/병원 등)으로 대체 필터링.
    """
    query = "SELECT DISTINCT yadm_nm, addr, cl_cd_nm FROM hospital WHERE 1=1"
    params = []
    if name:
        query += " AND yadm_nm ILIKE %s"
        params.append(f"%{name}%")
    if region:
        query += " AND addr ILIKE %s"
        params.append(f"%{region}%")
    if department:
        query += " AND cl_cd_nm ILIKE %s"
        params.append(f"%{department}%")
    query += " LIMIT %s"
    params.append(limit)

    with _get_conn() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(query, params)
            return cur.fetchall()


def find_pharmacies(name=None, region=None, limit=5):
    query = "SELECT yadm_nm, addr, telno FROM pharmacy WHERE 1=1"
    params = []
    if name:
        query += " AND yadm_nm ILIKE %s"
        params.append(f"%{name}%")
    if region:
        query += " AND addr ILIKE %s"
        params.append(f"%{region}%")
    query += " LIMIT %s"
    params.append(limit)

    with _get_conn() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(query, params)
            return cur.fetchall()


def find_drug_info(item_name, limit=3):
    """
    drug_permit 테이블에는 제형/복용법/보관방법/전문-일반 구분 컬럼이 없음.
    현재 스키마에 실제 존재하는 컬럼만 조회.
    """
    query = """
        SELECT item_name, entp_name, item_permit_date, item_ingr_name, prduct_type
        FROM drug_permit
        WHERE item_name ILIKE %s
        LIMIT %s
    """
    with _get_conn() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(query, (f"%{item_name}%", limit))
            return cur.fetchall()