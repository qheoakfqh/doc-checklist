# 문서 체크리스트

현장 서류 체크리스트 프로그램 (Windows).

## 받기
**[DocChecklist.exe 받기](https://github.com/qheoakfqh/doc-checklist/releases/latest/download/DocChecklist.exe)**
받아서 실행 → [예] 누르면 설치·업데이트 끝.

## 폰·웹
**https://qheoakfqh.github.io/doc-checklist/** (docs 폴더 = 웹. 고치면 1~2분 뒤 자동 반영)

## 현장 툴킷 (폰)
**https://qheoakfqh.github.io/doc-checklist/toolkit/** (docs/toolkit 폴더) — '사무실 PC 문서' 앱과 IFC 작업계획서 사무실 인쇄 포함

## 구조
- `app/checklist.py` : 실제 프로그램. 여기를 고치면 모든 PC가 **다음에 켤 때 자동으로** 새 버전을 씀.
- `app/version.txt` : 프로그램 버전. checklist.py를 고치면 이 숫자도 올려야 PC들이 새로 받음.
- `launcher/launcher.py` : 껍데기 exe. 새 부품(라이브러리)이 필요할 때만 고침 → GitHub가 exe를 자동으로 새로 만듦.
