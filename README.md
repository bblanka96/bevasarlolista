# Bevásárlólista – Docker Swarm projekt

Felhőszámítás projektfeladat. Egyszerű bevásárlólista webalkalmazás, amely Docker Swarm
környezetben fut három különböző, együttműködő szolgáltatással.

## Az alkalmazás célja

A felhasználó a böngészőben tételeket vehet fel a bevásárlólistára (pl. „tej”), megnézheti
a listát, és törölheti a tételeket. Az adatok Redis adatbázisban tárolódnak, tartós volume-on.
Az oldal alján látszik, melyik konténer (replika) szolgálta ki a kérést, így a terheléselosztás
és a skálázás is jól bemutatható.

## Architektúra

```mermaid
flowchart LR
    U[Felhasználó / böngésző] -->|HTTPS| CF[Cloudflare Quick Tunnel]
    CF -->|http://localhost:8080| WEB

    subgraph Swarm["Docker Swarm stack: bevasarlas"]
        subgraph webnet["overlay hálózat: webnet"]
            WEB["web<br/>Nginx – 2 replika<br/>publikált port: 8080"]
            APP["app<br/>Python Flask – 2 replika<br/>saját image"]
        end
        subgraph dbnet["overlay hálózat: dbnet"]
            REDIS["redis<br/>Redis 7.4 – 1 replika"]
        end
        WEB -->|http://app:5000| APP
        APP -->|redis:6379| REDIS
        REDIS --- VOL[("volume: redis-data")]
        SEC{{"secret: redis_password"}} -.-> APP
        SEC -.-> REDIS
    end
```

| Service | Image | Feladat | Replika |
|---------|-------|---------|---------|
| `web` | `<DOCKER_USER>/bevasarlolista-web:1.0` (saját, Nginx alapú) | HTTP belépési pont, reverse proxy az `app` felé | 2 |
| `app` | `<DOCKER_USER>/bevasarlolista-app:1.0` (saját, Python/Flask) | Üzleti logika: tétel felvétele, listázása, törlése | 2 |
| `redis` | `redis:7.4-alpine` | Tartós adattárolás (`--appendonly yes`, volume) | 1 |

**Hálózat és biztonság**

- A szolgáltatások név alapján érik el egymást (`app`, `redis`) a Swarm beépített DNS-én keresztül.
- Csak a `web` service publikál portot (8080). Az `app` és a `redis` kívülről nem érhető el.
- A `redis` csak a `dbnet` hálózaton van, a `web` nem látja.
- A Redis jelszó Docker secretben van (`redis_password`), nem kerül a repóba.
- Minden service-nek van `restart_policy`-je, a saját image-eknek és a Redisnek healthchecke.
- A `redis` a manager node-ra van kötve (`placement`), így a volume mindig ugyanott marad.

## Fájlok

```
.
├── app/
│   ├── app.py            # Flask alkalmazás
│   ├── requirements.txt
│   └── Dockerfile
├── web/
│   ├── nginx.conf        # reverse proxy: / -> http://app:5000
│   └── Dockerfile
├── stack.yml             # Swarm stackfájl
└── README.md
```

## Előfeltételek

- Docker (Swarm módban), pl. GitHub Codespacesben vagy Linuxos gépen
- Docker Hub fiók az image-ekhez
- `cloudflared` a nyilvános URL-hez

## Build és telepítés

```bash
# 1. Image-ek megépítése és feltöltése a Docker Hubra
export DOCKER_USER=<docker-hub-felhasznalonev>
docker login
docker build -t $DOCKER_USER/bevasarlolista-app:1.0 ./app
docker build -t $DOCKER_USER/bevasarlolista-web:1.0 ./web
docker push $DOCKER_USER/bevasarlolista-app:1.0
docker push $DOCKER_USER/bevasarlolista-web:1.0

# 2. Swarm létrehozása
docker swarm init
docker node ls

# 3. Jelszó létrehozása Docker secretként (nem kerül fájlba)
printf 'IdeEgyErosJelszo' | docker secret create redis_password -

# 4. A stack telepítése
docker stack deploy -c stack.yml bevasarlas
docker stack services bevasarlas
docker stack ps bevasarlas
```

Az alkalmazás ezután a `http://localhost:8080` címen érhető el.

## Nyilvános elérés

```bash
cloudflared tunnel --url http://localhost:8080
```

A parancs kiír egy `https://....trycloudflare.com` címet, ez az alkalmazás nyilvános URL-je.

**Nyilvános URL:** _https://converter-compared-printed-installations.trycloudflare.com/_

## Tesztelés

**1. Funkcionális teszt:** a böngészőben vegyünk fel egy tételt (pl. „tej”), majd frissítsük az
oldalt. A tétel megjelenik a listában.

**2. Skálázás:**
```bash
docker service scale bevasarlas_app=3
docker service ls
```
Az oldalt többször frissítve a „Kiszolgáló konténer” értéke változik.

**3. Hibatűrés:** egy `app` konténer leállítása után a Swarm újat indít helyette.
```bash
docker ps --filter name=bevasarlas_app
docker rm -f <konténer-azonosító>
docker service ps bevasarlas_app
```

**4. Perzisztencia:** a Redis konténer újralétrehozása után az adatok megmaradnak.
```bash
docker service update --force bevasarlas_redis
```
Utána az oldalon ugyanaz a lista látszik.

**5. Külső elérés:** a nyilvános URL megnyitása mobilinternetről vagy másik hálózatról.

## Ismert korlátozások

- Egyetlen Swarm node-on fut, ezért node-szintű hibatűrést nem mutat be.
- A Cloudflare Quick Tunnel URL-je ideiglenes, minden indításkor új címet kap.
- A Redis egy példányban fut; a volume csak azon a node-on érhető el, ahol létrejött.
- Nincs felhasználókezelés, a lista mindenki számára közös.
