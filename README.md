# 일본 오프라인 진출 대시보드

지피덤 · 한스킨 · 이너랩의 일본 오프라인 진출 할 일을 한눈에 보는 대시보드입니다.

## 어떻게 움직이나요
1. **입력은 구글 시트**의 `할 일 목록` 탭에서 합니다.
2. GitHub Actions가 **1시간마다** 시트를 가져와서
   - `data/tasks.csv` 에 최신 목록을 저장하고
   - 이전과 달라진 점을 `CHANGELOG.md` 와 `data/changelog.json` 에 기록하고
   - `docs/index.html` 대시보드를 다시 만듭니다.
3. 바뀐 게 있으면 커밋으로 남습니다. 커밋 목록이 곧 수정 이력입니다.

## 파일
| 경로 | 내용 |
|---|---|
| `scripts/sync.py` | 시트 가져오기, 변경 비교, HTML 만들기 |
| `template/index.html` | 대시보드 디자인 (여기를 고치면 화면이 바뀜) |
| `data/tasks.csv` | 최신 할 일 목록 |
| `CHANGELOG.md` | 변경 기록 |
| `docs/index.html` | 완성된 대시보드 |

## 설정
- **Settings > Secrets and variables > Actions > Variables** 에 `SHEET_CSV_URL` (시트 '웹에 게시' CSV 주소)
- 웹 주소로 보려면 **Settings > Pages > Source: GitHub Actions**
- 지금 바로 동기화: **Actions > 시트 동기화 > Run workflow**

## 로컬 테스트
```bash
python scripts/sync.py --csv 내려받은파일.csv
open docs/index.html
```
