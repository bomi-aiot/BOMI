# robot/ai_chat/src/apis/medical_apis.py
import os
import requests
from dotenv import load_dotenv
import xmltodict

load_dotenv()


class MedicalDataClient:
    def __init__(self):
        self.hospital_key = os.getenv("HIRA_HOSPITAL_API_KEY")
        self.pharmacy_key = os.getenv("HIRA_PHARMACY_API_KEY")
        self.dur_key = os.getenv("DUR_PRDLST_API_KEY")


    def _get(self, url, params, key, timeout=15):
        query = {
            **params,
            "serviceKey": key,
            "pageNo": 1,
            "numOfRows": 10,
            "_type": "json",
        }
        resp = requests.get(url, params=query, timeout=timeout)
        resp.raise_for_status()

        # JSON을 지원 안 하고 XML로 주는 오퍼레이션 대응
        try:
            data = resp.json()
        except requests.exceptions.JSONDecodeError:
            data = xmltodict.parse(resp.text)
            # xmltodict는 루트 태그가 'response'로 잡힘
            data = {"response": data.get("response", data)}

        try:
            body = data["response"]["body"]
            items = body.get("items")
            if items is None:
                return []
            return items.get("item", items)
        except (KeyError, TypeError):
            return data

    def get_hospital_info(self, sido_cd=None, sgg_cd=None, yadm_nm=None):
        url = "https://apis.data.go.kr/B551182/hospInfoServicev2/getHospBasisList"
        params = {}
        if sido_cd:
            params["sidoCd"] = sido_cd
        if sgg_cd:
            params["sgguCd"] = sgg_cd
        if yadm_nm:
            params["yadmNm"] = yadm_nm
        return self._get(url, params, self.hospital_key)

    def get_pharmacy_info(
        self,
        sido_cd=None,
        sgg_cd=None,
        emdong_nm=None,
        yadm_nm=None,
        x_pos=None,
        y_pos=None,
        radius=None,
    ):
        url = "https://apis.data.go.kr/B551182/pharmacyInfoService/getParmacyBasisList"
        params = {}
        if sido_cd:
            params["sidoCd"] = sido_cd
        if sgg_cd:
            params["sgguCd"] = sgg_cd
        if emdong_nm:
            params["emdongNm"] = emdong_nm
        if yadm_nm:
            params["yadmNm"] = yadm_nm
        if x_pos:
            params["xPos"] = x_pos
        if y_pos:
            params["yPos"] = y_pos
        if radius:
            params["radius"] = radius
        return self._get(url, params, self.pharmacy_key)

    def get_dur_elderly_caution(self, item_name=None, item_seq=None):
        """노인주의 정보조회"""
        url = "https://apis.data.go.kr/1471000/DURPrdlstInfoService03/getOdsnAtentInfoList03"
        params = {}
        if item_name:
            params["itemName"] = item_name
        if item_seq:
            params["itemSeq"] = item_seq
        return self._get(url, params, self.dur_key)

    def get_dur_combination_taboo(self, item_name=None, item_seq=None):
        """병용금기 정보조회"""
        url = "https://apis.data.go.kr/1471000/DURPrdlstInfoService03/getUsjntTabooInfoList03"
        params = {}
        if item_name:
            params["itemName"] = item_name
        if item_seq:
            params["itemSeq"] = item_seq
        return self._get(url, params, self.dur_key)