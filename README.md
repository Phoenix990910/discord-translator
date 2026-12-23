# 번역 봇

- **🌐 번역 버튼**: 모든 채널의 채팅마다 봇이 [🌐 번역] 버튼을 답장으로 단다 → 누른 사람의 디스코드 앱 언어로, 그 사람에게만 번역이 보임 (버튼은 계속 남고, 봇을 재시작해도 작동)
- **우클릭 메뉴**: 메시지 우클릭(모바일은 길게 누르기) → **앱** → **번역** → 내 디스코드 앱 언어로 번역 (나에게만 보임)
- 번역 결과 아래 메뉴에서 다른 언어로 바꿀 수 있음

## 1. 개발자 포털 설정
1. https://discord.com/developers/applications → 내 앱 → **Bot**
   - **Reset Token**으로 토큰 복사
   - **Privileged Gateway Intents**에서 **MESSAGE CONTENT INTENT** 켜기 (꼭 필요)
2. **OAuth2 → URL Generator**
   - Scopes: `bot`, `applications.commands`
   - Bot Permissions: View Channels, Send Messages, Send Messages in Threads, Embed Links, Read Message History
   - 생성된 URL로 서버에 초대

또는 아래 주소에서 `CLIENT_ID`만 바꿔서 사용:
```
https://discord.com/oauth2/authorize?client_id=CLIENT_ID&scope=bot+applications.commands&permissions=274877991936
```

## 2. 실행
```
python -m pip install -r requirements.txt
copy .env.example .env      # 그리고 .env에 토큰 붙여넣기
python bot.py
```

## 동작
- 번역 엔진: 무료 Google 번역 → 막히면 자동으로 MyMemory(무료)로 대체
  - MyMemory 무료 한도: 하루 약 5,000자
- 같은 메시지·언어의 번역 결과는 저장해 두고 재사용 (봇 재시작 시 초기화)
- 메뉴 언어 추가/변경: `languages.py`의 `LANG_INFO`. 메뉴에는 앞 25개만 나옴
