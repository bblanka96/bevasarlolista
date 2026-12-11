import socket

import redis
from flask import Flask, redirect, render_template_string, request

app = Flask(__name__)

# A jelszót Docker secretből olvassuk (nem kerül a kódba / repóba)
with open("/run/secrets/redis_password") as f:
    PASSWORD = f.read().strip()

# "redis" = a Swarm service neve, a Swarm beépített DNS-e oldja fel
db = redis.Redis(host="redis", port=6379, password=PASSWORD, decode_responses=True)

PAGE = """
<!doctype html>
<html lang="hu">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Bevásárlólista</title>
  <style>
    body { font-family: sans-serif; max-width: 500px; margin: 30px auto; padding: 0 16px; }
    li { margin: 6px 0; }
    li form { display: inline; }
  </style>
</head>
<body>
  <h1>Bevásárlólista</h1>
  <form method="post" action="/add">
    <input name="item" placeholder="pl. tej" required>
    <button>Hozzáadás</button>
  </form>
  <ul>
    {% for item in items %}
      <li>{{ item }}
        <form method="post" action="/delete">
          <input type="hidden" name="item" value="{{ item }}">
          <button>Törlés</button>
        </form>
      </li>
    {% else %}
      <li><i>A lista üres.</i></li>
    {% endfor %}
  </ul>
  <p><small>Kiszolgáló konténer: {{ hostname }}</small></p>
</body>
</html>
"""


@app.route("/")
def index():
    items = db.lrange("lista", 0, -1)
    return render_template_string(PAGE, items=items, hostname=socket.gethostname())


@app.route("/add", methods=["POST"])
def add():
    item = request.form.get("item", "").strip()
    if item:
        db.rpush("lista", item)
    return redirect("/")


@app.route("/delete", methods=["POST"])
def delete():
    db.lrem("lista", 1, request.form.get("item", ""))
    return redirect("/")


@app.route("/health")
def health():
    db.ping()
    return "ok"


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
