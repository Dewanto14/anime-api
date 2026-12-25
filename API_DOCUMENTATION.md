# Dokumentasi Teknis & Audit — Kuhi Anime API (`Dewanto14/anime-api`)

> **Status Audit:** Read-only (tidak ada perubahan kode atau deployment yang dilakukan).  
> **Versi Aplikasi:** `Kuhi API v2.0` (`src/main.py`)  
> **Sumber Kebenaran:** Analisis langsung terhadap kode aktual repository ini.

---

## 1. Struktur Project

### Pohon Folder & File

```text
.
├── api.py                      # Entry point lokal (uvicorn) & import objek FastAPI `app`
├── requirements.txt            # Daftar dependency Python (fastapi, uvicorn, httpx)
├── README.md                   # Dokumentasi bawaan repository
├── LICENSE                     # Lisensi project
├── .gitignore
├── assets/                     # Aset statis yang di-mount ke /assets (jika folder ada)
└── src/
    ├── __init__.py
    ├── main.py                 # Inisialisasi FastAPI, CORS, mount /assets, proxy HLS, halaman UI `/`
    ├── config.py               # Konstanta global (User-Agent, AniList URL, Miruro pipe URLs)
    ├── endpoints.py            # Seluruh router endpoint di bawah prefix `/anime`
    ├── extractor.py            # Client GraphQL AniList & fallback Miruro pipe (raw episodes)
    ├── parser.py               # Image proxy wrapper, Base64/Gzip encode/decode pipe, slug helper
    ├── queries.py              # Fragmen GraphQL (`MEDIA_LIST_FIELDS`, `MEDIA_FULL_FIELDS`)
    └── providers/
        ├── __init__.py
        ├── _cache.py           # In-memory TTL cache sederhana (`_store: dict`)
        ├── _http.py            # Helper HTTP async (`fetch_text`, `fetch_json`) berbasis httpx
        ├── _match.py           # Utilitas pencocokan judul anime antar sumber
        ├── _media.py           # Builder context media (AniList + arm.haglund.dev + api.ani.zip)
        ├── _race.py            # Orchestrator paralel (race) 10 provider native + latency tracker
        ├── anineko.py          # Provider native
        ├── anizone.py          # Provider native (mendukung subtitles eksplisit)
        ├── anikoto.py          # Provider native (mendukung subtitles eksplisit)
        ├── reanime.py          # Provider native (mendukung subtitles eksplisit)
        ├── aniwaves.py         # Provider native
        ├── kaa.py              # Provider native
        ├── anibd.py            # Provider native
        ├── animegg.py          # Provider native
        ├── mkissa.py           # Provider native
        └── animeonsen.py       # Provider native (mendukung subtitles eksplisit)
```

### Fungsi File Penting

| File | Fungsi Utama |
| --- | --- |
| `api.py` | Entry point aplikasi. Meng-import `app` dari `src.main` dan menjalankan `uvicorn.run("src.main:app", host="0.0.0.0", port=8000, reload=True)` saat dijalankan langsung. |
| `src/main.py` | Membuat instance `FastAPI(title="Kuhi API", version="2.0")`, memasang `CORSMiddleware`, me-mount `/assets`, mendaftarkan `router` dengan prefix `/anime`, menyediakan endpoint proxy HLS (`/proxy_m3u8`, `/proxy_segment`), dan halaman HTML interaktif `/`. |
| `src/endpoints.py` | Mendefinisikan seluruh endpoint API untuk metadata, pencarian, filter, jadwal, episode, status provider, fallback pipe sources, dan ekstraksi stream all-in-one (`/anime/extract/{query}`). |
| `src/extractor.py` | Menyediakan `anilist_query()` (POST ke `https://graphql.anilist.co`) dan `fetch_raw_episodes()` (GET ke fallback Miruro pipe). |
| `src/parser.py` | Membungkus URL gambar melalui `https://serveproxy.com/url?url=...` (`proxy_deep_images`), meng-encode/decode payload pipe Miruro (Base64 URL-safe + Gzip), dan `deep_translate()` untuk ID episode base64. |
| `src/queries.py` | Menyimpan fragmen GraphQL `MEDIA_LIST_FIELDS` dan `MEDIA_FULL_FIELDS`. |
| `src/config.py` | Menyimpan `BASE_HEADERS`, `ANILIST_URL`, `MIRURO_BASE_URLS`, dan helper `iter_miruro_pipe_targets()`. |
| `src/providers/_race.py` | Menjalankan 10 provider native secara paralel (`race_watch` dan `merged_episodes`), mengelola cache watch 45 detik, mencatat latensi EMA, dan menggabungkan subtitle (`merge_subtitles`). |
| `src/providers/_media.py` | Mengambil metadata ringkas dari AniList + pemetaan ID dari `arm.haglund.dev` secara paralel, lalu memanggil `api.ani.zip/mappings`. |
| `src/providers/_cache.py` | In-memory dictionary cache tanpa batas ukuran (no eviction) dengan TTL: `SHOW_IDENTITY_TTL` (6 jam), `MAPPING_TTL` (24 jam), `EPISODES_TTL` (1 jam). |

### Teknologi & Dependency

- **Bahasa:** Python 3 (async/await)
- **Framework:** FastAPI (`>=` tidak dikunci / unpinned di `requirements.txt`)
- **ASGI Server:** Uvicorn
- **HTTP Client:** `httpx` (`AsyncClient`)
- **Daftar `requirements.txt`:**
  ```text
  fastapi
  uvicorn
  httpx
  ```
- **Frontend bawaan (`/`):** HTML + Vanilla JS + `hls.js@latest` dari CDN jsDelivr.

---

## 2. Arsitektur API

### Diagram Alur Request

```mermaid
flowchart LR
    FE[Frontend / Client] --> FA[FastAPI App<br/>src/main.py]
    FA -->|/anime/*| RT[APIRouter<br/>src/endpoints.py]
    FA -->|/proxy_m3u8 & /proxy_segment| PX[HLS Proxy<br/>httpx + Referer]

    RT -->|Metadata, Search, Info, Schedule| AL[AniList GraphQL<br/>graphql.anilist.co]
    RT -->|/episodes & /extract| RC[Provider Race<br/>src/providers/_race.py]

    RC --> MD[_media.py<br/>AniList + ARM + Ani.zip]
    RC -->|Parallel / First-Wins| NP[10 Native Providers<br/>src/providers/*.py]
    RC -->|Fallback jika gagal| MP[Miruro Pipe<br/>miruro.ru / .bz / .online]

    RT --> IMG[proxy_deep_images<br/>serveproxy.com]
    PX --> CDN[Upstream Video CDN]
```

### Tabel Seluruh Endpoint

> Semua route di `src/endpoints.py` dipasang dengan prefix **`/anime`** oleh `app.include_router(router, prefix="/anime")` di `src/main.py`.

| Method | Path | Kategori | Parameter / Query | Kegunaan |
| --- | --- | --- | --- | --- |
| `GET` | `/` | UI | — | Halaman HTML explorer interaktif & test player HLS. |
| `GET` | `/proxy_m3u8` | Proxy | `url` (req), `referer` (req) | Mem-proxy playlist `.m3u8` dengan menyuntikkan header `Referer` dan menulis ulang URL playlist/segmen ke endpoint proxy lokal. |
| `GET` | `/proxy_segment` | Proxy | `url` (req), `referer` (req) | Mem-proxy segmen video (`video/mp2t`) dengan header `Referer`. |
| `GET` | `/anime/search` | Pencarian | `query` (req), `page=1`, `per_page=20` (1–50) | Pencarian anime lengkap via AniList (`SEARCH_MATCH`). |
| `GET` | `/anime/suggestions` | Pencarian | `query` (req, min 1 char) | Autocomplete ringan (maks 8 hasil). |
| `GET` | `/anime/filter` | Metadata | `genre`, `tag`, `year`, `season`, `format`, `status`, `sort=POPULARITY_DESC`, `page=1`, `per_page=20` | Filter kombinasi ke AniList GraphQL. |
| `GET` | `/anime/genres` | Metadata | — | Daftar seluruh genre dari `GenreCollection` AniList. |
| `GET` | `/anime/spotlight` | Metadata | — | Top 10 anime dengan sort `TRENDING_DESC, POPULARITY_DESC`. |
| `GET` | `/anime/trending` | Metadata | `page=1`, `per_page=20` | Daftar anime trending. |
| `GET` | `/anime/popular` | Metadata | `page=1`, `per_page=20` | Daftar anime paling populer. |
| `GET` | `/anime/upcoming` | Metadata | `page=1`, `per_page=20` | Daftar anime `NOT_YET_RELEASED`. |
| `GET` | `/anime/recent` | Metadata | `page=1`, `per_page=20` | Daftar anime `RELEASING` terbaru (`START_DATE_DESC`). |
| `GET` | `/anime/schedule` | Metadata | `page=1`, `per_page=20` | Jadwal tayang episode mendatang (`airingSchedules`). |
| `GET` | `/anime/info/{anilist_id}` | Detail Anime | `anilist_id` (path, int) | Detail lengkap anime (`MEDIA_FULL_FIELDS`: characters, staff, relations, recommendations, stats, trailer, dll). |
| `GET` | `/anime/anime/{anilist_id}/characters` | Detail Anime | `anilist_id` (path, int), `page=1`, `per_page=25` | Daftar karakter & pengisi suara. *(Perhatikan duplikasi prefix `/anime/anime/...`.)* |
| `GET` | `/anime/anime/{anilist_id}/relations` | Detail Anime | `anilist_id` (path, int) | Relasi anime (sequel, prequel, spin-off). *(Duplikasi prefix `/anime/anime/...`.)* |
| `GET` | `/anime/anime/{anilist_id}/recommendations` | Detail Anime | `anilist_id` (path, int), `page=1`, `per_page=10` | Rekomendasi anime serupa. *(Duplikasi prefix `/anime/anime/...`.)* |
| `GET` | `/anime/episodes/{anilist_id}` | Episode | `anilist_id` (path, int) | Menggabungkan daftar episode dari 10 provider native; fallback ke Miruro pipe jika semua gagal. |
| `GET` | `/anime/sources` | Stream (Legacy) | `episodeId` (req), `provider` (req), `anilistId` (req), `category="sub"` | Mengambil stream source langsung lewat Miruro pipe (bukan native race). |
| `GET` | `/anime/extract/{query}` | Stream & Subtitle | `query` (path: AniList ID atau judul/slug), `e=1`, `type="sub"` (`sub`/`dub`), `provider=None` | Endpoint all-in-one: resolve ID → race provider native → return `streams` + `subtitles` (fallback ke Miruro pipe). |
| `GET` | `/anime/providers/status` | Diagnostik | — | Status provider native, ranking, provider tersedia, dan rata-rata latensi in-memory. |
| `GET` | `/anime/bridge-status` | Diagnostik | — | Alias identik dari `/anime/providers/status`. |

### Contoh Request & Response JSON Aktual (Berdasarkan Kode)

#### `GET /anime/suggestions?query=violet`
```json
{
  "suggestions": [
    {
      "id": 21827,
      "title": "Violet Evergarden",
      "title_romaji": "Violet Evergarden",
      "poster": "https://serveproxy.com/url?url=https://...",
      "format": "TV",
      "status": "FINISHED",
      "year": 2018,
      "episodes": 13
    }
  ]
}
```

#### `GET /anime/search?query=violet&page=1&per_page=20`
(Pola yang sama dipakai oleh `/filter`, `/trending`, `/popular`, `/upcoming`, `/recent`, `/schedule`)
```json
{
  "page": 1,
  "perPage": 20,
  "total": 100,
  "hasNextPage": true,
  "results": [
    {
      "id": 21827,
      "title": { "romaji": "...", "english": "...", "native": "..." },
      "coverImage": {
        "large": "https://serveproxy.com/url?url=https://...",
        "extraLarge": "https://serveproxy.com/url?url=https://..."
      },
      "bannerImage": "https://serveproxy.com/url?url=https://...",
      "format": "TV",
      "season": "WINTER",
      "seasonYear": 2018,
      "episodes": 13
    }
  ]
}
```

#### `GET /anime/episodes/{anilist_id}` (Native Path)
```json
{
  "anilistId": 21827,
  "source": "native",
  "providers": {
    "anineko": {
      "episodes": {
        "sub": [ ... ],
        "dub": [ ... ]
      }
    }
  }
}
```
> Jika seluruh provider native gagal, response berasal dari fallback Miruro pipe (struktur internal mengikuti respons pipe dan **belum diketahui pasti** tanpa pengujian live).

#### `GET /anime/extract/21827?e=1&type=sub` (Native Path)
```json
{
  "anilistId": 21827,
  "episode": 1,
  "type": "sub",
  "provider": "anineko",
  "defaultProvider": "anineko",
  "requestedProvider": null,
  "streams": [
    {
      "url": "https://...",
      "type": "hls",
      "referer": "https://...",
      "subtitles": [
        { "url": "https://...", "...": "..." }
      ]
    }
  ],
  "subtitles": [
    { "url": "https://...", "...": "..." }
  ]
}
```
> Catatan: field `subtitleCount` **tidak ada**; frontend dapat menghitung `data.subtitles.length`. Tidak semua provider mengembalikan struktur objek stream/subtitle yang identik.

#### `GET /anime/providers/status`
```json
{
  "defaultProvider": "anineko",
  "ranking": ["anineko", "anizone", "anikoto", "reanime", "aniwaves", "kaa", "anibd", "animegg", "mkissa", "animeonsen"],
  "available": ["anineko", "anizone", "..."],
  "latency": {
    "anineko": { "avg_seconds": 1.23, "episodes_seconds": 0.95, "failures": 0 }
  }
}
```

---

## 3. Sumber Data dan Provider

- **Metadata Anime:** Diperoleh dari API GraphQL eksternal **AniList** (`https://graphql.anilist.co`).
- **Pemetaan ID Eksternal (`src/providers/_media.py`):**
  - `https://arm.haglund.dev/api/v2/ids?source=anilist&id={id}` (untuk `idMal` & mapping ID lain)
  - `https://api.ani.zip/mappings?anilist_id={id}` (untuk mapping episode/judul)
- **Daftar 10 Provider Native (urutan `RANKING` di `src/providers/_race.py`):**
  1. `anineko`
  2. `anizone` *(mengisi field `subtitles` eksplisit)*
  3. `anikoto` *(mengisi field `subtitles` eksplisit)*
  4. `reanime` *(mengisi field `subtitles` eksplisit)*
  5. `aniwaves`
  6. `kaa`
  7. `anibd`
  8. `animegg`
  9. `mkissa`
  10. `animeonsen` *(mengisi field `subtitles` eksplisit)*
- **Fallback Eksternal (Legacy Pipe):**
  - `https://www.miruro.ru/api/secure/pipe?e=...`
  - `https://www.miruro.bz/api/secure/pipe?e=...`
  - `https://www.miruro.online/api/secure/pipe?e=...`
  - Ranking fallback di `extract_simple`: `["zoro", "bee", "telli", "arc", "yugen", "jet", "neo", "kiwi"]`.
- **Pencarian Berdasarkan ID atau Judul (`/anime/extract/{query}`):**
  - Jika `query.isdigit()` → dianggap `anilist_id`, tetap memanggil GraphQL AniList untuk cek `format`. Jika `format == "MOVIE"`, `episode` dipaksa menjadi `1`.
  - Jika bukan angka → `query.replace("-", " ")` dicari ke AniList dengan `perPage: 1, sort: SEARCH_MATCH`, lalu diambil hasil pertama.
- **Pemilihan SUB/DUB, Server, Kualitas, dan Subtitle:**
  - `type` query param hanya menerima `"sub"` atau `"dub"`.
  - `provider` query param bersifat opsional. Jika diisi, provider tersebut dicoba **lebih dulu secara serial**; jika gagal, baru dilakukan race paralel ke sisa provider.
  - Subtitle digabung dan dideduplikasi berdasarkan `url` oleh `merge_subtitles()` di `src/providers/_race.py`.
  - Semua URL gambar dalam response dibungkus ke `https://serveproxy.com/url?url=...` oleh `proxy_deep_images()`.

---

## 4. Alur Streaming

```mermaid
sequenceDiagram
    participant FE as Frontend / hls.js
    participant API as Kuhi API
    participant AL as AniList / ARM / Ani.zip
    participant P as 10 Native Providers
    participant PX as /proxy_m3u8 & /proxy_segment
    participant CDN as Upstream Video CDN

    FE->>API: GET /anime/extract/{query}?e=1&type=sub
    API->>AL: Resolve AniList ID + media context (get_media + get_anizip)
    API->>P: race_watch() (parallel, FIRST_COMPLETED, timeout 75s)
    P-->>API: Winner stream URL + referer + subtitles
    API-->>FE: JSON { streams, subtitles, provider }
    FE->>PX: GET /proxy_m3u8?url=...&referer=...
    PX->>CDN: GET .m3u8 (with Referer header)
    CDN-->>PX: Playlist text
    PX-->>FE: Rewritten playlist (/proxy_segment?url=...&referer=...)
    FE->>PX: GET /proxy_segment?url=...&referer=...
    PX->>CDN: GET video segment (with Referer header)
    CDN-->>PX: Binary bytes (video/mp2t)
    PX-->>FE: Streamed full body in memory
```

- **Format Stream:** Pada UI bawaan (`src/main.py`), player mencari stream bertipe `hls` dan memutarnya lewat `hls.js`. Format lain (jika ada dari provider tertentu) bergantung pada implementasi masing-masing provider.
- **Proxy & Header:** `proxy_m3u8` dan `proxy_segment` menyuntikkan header `Referer` dari upstream agar CDN tidak menolak request. Tidak ada mekanisme autentikasi API pada proxy ini.
- **Proses Paling Lama (Berdasarkan Kode):**
  1. `race_watch()` menunggu hingga `WATCH_TIMEOUT = 75.0` detik jika semua provider lambat, ditambah blok `finally` yang menunggu task sisa hingga `8.0` detik lagi.
  2. `merged_episodes()` menunggu hingga `EPISODES_TIMEOUT = 60.0` detik untuk provider paling lambat karena menggunakan `asyncio.gather()`.
  3. `/proxy_segment` mengunduh seluruh segmen video ke RAM (`resp.content`) sebelum mengembalikannya ke client.

---

## 5. Analisis Performa (Berdasarkan Analisis Statis Kode)

> Catatan: Poin-poin di bawah adalah temuan analisis statis dari kode; belum dilakukan benchmark atau profiling runtime.

1. **Pembuatan `httpx.AsyncClient` Baru di Setiap Request:** Tidak ada connection pooling global (`AsyncClient` dibuat dan ditutup di setiap pemanggilan `anilist_query`, `fetch_text`, `fetch_json`, `proxy_m3u8`, dan `proxy_segment`).
2. **Request Serial pada `build_ctx()`:** Di `src/providers/_media.py`, `get_media()` dijalankan paralel (`ARM` + `AniList`), tetapi `get_anizip()` dipanggil **setelah** `get_media()` selesai.
3. **`merged_episodes()` Menggunakan `asyncio.gather()`:** Berbeda dengan `race_watch()` yang `FIRST_COMPLETED`, `/anime/episodes/{id}` menunggu **seluruh 10 provider** selesai (atau timeout 60 detik).
4. **Potensi Pembengkakan Request di `race_watch()`:** Meskipun satu pemenang sudah ditemukan, blok `finally` di `src/providers/_race.py` masih menunggu task lain hingga 8 detik sebelum membatalkannya.
5. **In-Memory Cache Tanpa Batas & Tidak Persisten di Serverless:** `_store` (`_cache.py`) dan `_watch_cache` (`_race.py`) adalah Python `dict` di memori tanpa batas ukuran (potensi memory leak pada server long-running) dan akan selalu reset pada cold start serverless Vercel.
6. **Tidak Ada Caching pada `get_anizip()` dan Metadata AniList:** Setiap request ke `/anime/episodes`, `/anime/extract`, `/anime/search`, dan `/anime/info` melakukan panggilan eksternal baru.
7. **Mengapa Judul Tertentu Berhasil & Lainnya Gagal:**
   - Pada `/extract/{query}` berbasis nama, API mengambil hanya `perPage: 1` dari AniList (`SEARCH_MATCH`) — jika judul tidak cocok persis atau ada season/OVA lain, ID yang dipilih bisa salah.
   - Pencocokan judul antar 10 provider bergantung pada scraper masing-masing site; perubahan DOM/proteksi bot di site target bisa membuat provider gagal diam-diam.
8. **Fallback Pipe Sangat Lambat:** Jika semua native provider gagal, fallback di `extract_simple` mencoba `ranking` (8 provider) × `MIRURO_BASE_URLS` (3 domain) secara serial dengan timeout 15 detik per request.

---

## 6. Error Handling dan Reliability

- **Mekanisme:** Menggunakan `HTTPException` FastAPI (404, 422, 500, 502) dan `try/except` yang mencetak error ke stdout (`print(...)`).
- **Inkonsistensi Format Error:**
  - Endpoint FastAPI mengembalikan `{"detail": "..."}` dengan pesan informal yang tidak seragam (mis. `"anime not found sorry"`, `"couldnt locate anime"`, `"not found"`, `"where the anime at"`).
  - `proxy_m3u8` / `proxy_segment` mengembalikan `Response` JSON manual status 400 untuk URL tidak valid, tetapi **tidak** menangani exception `httpx` atau status non-200 dari upstream.
- **Endpoint Rawan Timeout / Gagal:**
  - `/anime/extract/{query}` (timeout native 75s + 8s cleanup + fallback serial pipe).
  - `/anime/episodes/{anilist_id}` (timeout 60s menunggu semua 10 provider).
  - `/proxy_segment` (timeout 30s, rawan melebihi batas ukuran payload serverless).
- **Penyebab Umum Response Kosong / Gagal:**
  - Provider native mem-return `None` atau exception yang tertelan tanpa detail di `timings`.
  - Filter `audio="dub"` tidak tersedia di provider yang menang.
  - Perubahan struktur HTML/API di pihak ketiga (AniList, ARM, Ani.zip, 10 site provider, Miruro pipe).

---

## 7. Deployment (Vercel)

- **Status Konfigurasi Vercel:** Saat ini **belum ada** file `vercel.json` di repository.
- **Entry Point Serverless:** `api.py` (mengekspor objek FastAPI `app` dari `src.main`).
- **Environment Variables yang Dibutuhkan:**

| Variable | Wajib? | Fungsi |
| --- | --- | --- |
| *Tidak ada* | — | Tidak ditemukan penggunaan `os.getenv`, `os.environ`, atau `.env` di seluruh kode (`api.py`, `src/*.py`, `src/providers/*.py`). |

- **CORS:** Terkonfigurasi terbuka penuh di `src/main.py`:
  ```python
  allow_origins=["*"]
  allow_credentials=True
  allow_methods=["*"]
  allow_headers=["*"]
  ```
  *(Catatan: kombinasi `allow_origins=["*"]` dengan `allow_credentials=True` dapat ditolak browser untuk request dengan credentials.)*
- **Batas Serverless Vercel:**
  - Timeout fungsi serverless pada paket Hobby umumnya 10 detik (jauh di bawah `WATCH_TIMEOUT = 75.0` dan `EPISODES_TIMEOUT = 60.0` di `_race.py`).
  - `/proxy_segment` mem-proxy biner video utuh (`resp.content`), berisiko terkena batas ukuran response & konsumsi bandwidth Vercel.
  - Cache in-memory (`_store`, `_watch_cache`, `_latency`) tidak akan bertahan antar invocation serverless.

---

## 8. Integrasi Frontend

- **Pemetaan Endpoint ke Halaman Frontend:**
  - **Home / Discovery:** `/anime/spotlight`, `/anime/trending`, `/anime/popular`, `/anime/upcoming`, `/anime/recent`, `/anime/schedule`.
  - **Search Bar:** `/anime/suggestions` (autocomplete) dan `/anime/search` (halaman hasil).
  - **Halaman Detail Anime:** `/anime/info/{anilist_id}` (sudah mencakup karakter, staff, relasi, dan rekomendasi sekaligus).
  - **Daftar Episode:** `/anime/episodes/{anilist_id}`.
  - **Halaman Player:** `/anime/extract/{anilist_id}?e={ep}&type={sub|dub}`.
- **Bagian Response yang Bisa Berubah Antar Provider:**
  - Struktur field di dalam `streams[]` dan `subtitles[]` bergantung pada provider pemenang.
  - Pada fallback Miruro pipe, bentuk JSON berbeda dari response native.
- **Rekomendasi Format JSON Konsisten untuk Player:**
  Selalu pastikan frontend menerima objek dengan shape standar:
  ```json
  {
    "anilistId": 21827,
    "episode": 1,
    "type": "sub",
    "provider": "anineko",
    "streams": [{ "url": "...", "type": "hls", "referer": "..." }],
    "subtitles": [{ "url": "...", "label": "...", "lang": "..." }],
    "subtitleCount": 0
  }
  ```

---

## 9. Rekomendasi Prioritas (Tanpa Mengubah Kode Saat Ini)

| Prioritas | Temuan | Rekomendasi |
| --- | --- | --- |
| **Tinggi** | Tidak ada `vercel.json` & timeout race (60–75s) melebihi batas Vercel | Tambahkan `vercel.json`, sesuaikan timeout agar sesuai platform deployment, atau pertimbangkan hosting long-running (Railway/Fly.io/VPS) untuk proxy & cache. |
| **Tinggi** | `/proxy_m3u8` & `/proxy_segment` terbuka (open proxy) & tanpa streaming response | Validasi domain/URL yang boleh di-proxy (SSRF protection) dan gunakan `StreamingResponse` agar segmen video tidak dimuat utuh ke RAM. |
| **Sedang** | Pembuatan `httpx.AsyncClient` baru di setiap request | Gunakan satu shared `AsyncClient` via FastAPI lifespan untuk connection pooling. |
| **Sedang** | `race_watch()` masih menunggu 8s di blok `finally` setelah pemenang ditemukan | Batalkan task yang tersisa segera setelah winner diperoleh agar latency response lebih cepat. |
| **Sedang** | `get_anizip()` dipanggil serial setelah `get_media()` | Jalankan bersama `ARM` dan `AniList` dalam satu `asyncio.gather()`. |
| **Sedang** | Duplikasi prefix `/anime/anime/{id}/...` & inkonsistensi pesan error | Rapikan route menjadi `/anime/{id}/...` dan seragamkan error response. |
| **Rendah** | In-memory cache tanpa batas ukuran (`_store`, `_watch_cache`) | Tambahkan batas maksimum entri / LRU eviction atau gunakan Redis/Upstash untuk deployment serverless. |
| **Rendah** | Tidak ada field `subtitleCount` | Tambahkan `subtitleCount: len(subtitles)` pada response `/anime/extract/{query}` untuk mempermudah frontend. |
