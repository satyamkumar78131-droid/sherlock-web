# Sherlock Web

Username se social media accounts dhoondo — phone pe, browser se.

Original tool: [sherlock-project/sherlock](https://github.com/sherlock-project/sherlock) (MIT).
Ye wrapper usi library ko FastAPI ke peeche chalata hai.

## Chalao

```
pip install -r requirements.txt
uvicorn app:app --host 0.0.0.0 --port 8000
```

Phir browser me `http://localhost:8000` kholo, username daalo, Search dabao.

## Kya karta hai

- 462 sites pe username check karta hai (NSFW sites hamesha bahar).
- Mile hue accounts ki list deta hai — site ka naam + profile link.
- Koi data save nahi hota, koi login nahi. Sirf public profile URLs check hoti hain.
- Ek scan me 1–3 minute lagte hain.

## Note

- Kuch results galat bhi ho sakte hain (Sherlock ki detection heuristic hai) — link khol ke khud check karo.
- Apna username ya permission wala username hi dhoondo.
- Library `sherlock_project/` repo me vendored hai (MIT) — ek patch ke saath: har site ka pura page HTML store nahi hota, warna scan 512MB free plan pe OOM ho ke server restart kar deta tha. Scan 4 hisso me chalta hai, isliye poora 462-site scan ek baar me complete hota hai.
