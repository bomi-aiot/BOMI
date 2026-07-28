# robot/ai_chat/tests/test_ec2_query_manual.py
"""EC2 SSH 터널 경유로 실제 쿼리가 되는지 확인하는 수동 테스트."""
import sys, os
SRC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src")
sys.path.append(os.path.abspath(SRC_DIR))

from db.medical_repository import find_hospitals, find_pharmacies, find_drug_info

print("=== 병원 조회 ===")
print(find_hospitals(region="부산", limit=3))

print("\n=== 약국 조회 ===")
print(find_pharmacies(region="부산", limit=3))

print("\n=== 의약품 조회 ===")
print(find_drug_info("타이레놀", limit=3))