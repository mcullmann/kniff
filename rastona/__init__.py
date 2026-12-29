import os

# Bis 0.62 hieß Rastona „Kniff“. Startet sich eine Oberfläche von damals nach dem Update neu, bringt sie ihre Umgebung noch unter dem alten Namen mit.
for _k in [k for k in os.environ if k.startswith("KNIFF_")]:
    os.environ.setdefault("RASTONA_" + _k[6:], os.environ[_k])
