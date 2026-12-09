# ESG 캐러셀 인스타 업로드

- jpg/ : 슬라이드 (1080x1350 JPEG)
- caption_post.txt : 캡션·해시태그
- upload_carousel.py : Instagram API(graph.instagram.com) 캐러셀 게시
- Actions > "인스타 캐러셀 게시" > Run workflow 로 실행. publish 체크 안 하면 준비만 하고 게시 안 함.
- 토큰은 Settings > Secrets and variables > Actions 의 IG_ACCESS_TOKEN 에만 저장.

## 매일 운영 (2026-12 추가)
- gen/make_carousel.py : 캐러셀 생성기. 컬러 4종(olive/navy/terra/mono) × 요약 3종(list/qa/number), 마지막 장은 강의 문의 CTA(A/B)
- scripts/make_plan.py : 15일 테스트 계획표 → plan/schedule.json (게시 시간·디자인·캡션·해시태그 배치)
- scripts/queue_post.py : 사용자가 고른 주제를 queue/<날짜>/<슬롯>/ 에 예약 (approved 는 사용자가 고른 것만 true)
- scripts/publish_queue.py : Actions "예약 게시 (대기열)" 가 10분마다 실행. 승인 + 예약 시각 경과 + 3시간 이내인 것만 게시
- scripts/collect_insights.py, scripts/analyze.py : Actions "반응 수집·분석" 이 하루 3번 실행 → data/posts.json, insights.json, account.json, summary.json (대시보드용)
- samples/ : 디자인 유형별 미리보기
- 해시태그는 인스타 정책상 게시물당 최대 5개
