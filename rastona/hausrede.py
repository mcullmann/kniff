"""Ein Gespräch über eine Kamera von Home Assistant: Mikrofon hin, Ton zurück. Eigener Vorgang, gesteuert von haus.py.

Home Assistant vermittelt nur (camera/webrtc/offer), der Ton läuft danach als WebRTC zwischen diesem Rechner und der Kamera oder dem Vermittler
„go2rtc“. WebRTC kommt aus GStreamer; fehlt es, sagt das die erste Zeile, und Rastona bietet an, es einzurichten.

Befehle und Antworten sind je eine Zeile JSON auf der Standardeingabe und -ausgabe. Endet die Eingabe, endet das Gespräch.
Das Mikrofon ist nur offen, solange jemand spricht, und währenddessen ist der Lautsprecher stumm: Sonst hörte sich die Kamera selbst und es pfiffe.
"""
import json
import os
import re
import sys
import urllib.parse

# Was ein Gespräch überträgt: Name -> (Nummer, Takt, Wandler und Verpacker, Auspacker und Wandler)
SPRACHEN = {"OPUS": (111, 48000, "opusenc bitrate=32000 audio-type=voice ! rtpopuspay", "rtpopusdepay ! opusdec"),
            "PCMU": (0, 8000, "mulawenc ! rtppcmupay", "rtppcmudepay ! mulawdec"),
            "PCMA": (8, 8000, "alawenc ! rtppcmapay", "rtppcmadepay ! alawdec")}
BRAUCHT = ("webrtcbin", "nicesrc", "dtlsdec", "srtpenc", "opusenc", "rtpopuspay", "mulawenc", "pulsesrc", "pulsesink", "level", "volume", "appsrc", "appsink")


def helfer(eintraege):
    """iceServers aus Home Assistant -> (STUN-Adresse oder "", TURN-Adressen), so wie GStreamer sie schreibt"""
    stun, turn = "", []
    for e in eintraege if isinstance(eintraege, list) else []:
        adressen = e.get("urls") if isinstance(e, dict) else None
        for u in [adressen] if isinstance(adressen, str) else adressen or []:
            m = re.fullmatch(r"(stun|turns?):([\w.\-\[\]:]+)(\?[\w=&]+)?", u) if isinstance(u, str) else None
            if not m:
                continue
            if m[1] == "stun":
                stun = stun or f"stun://{m[2]}"
            elif e.get("username") and e.get("credential"):
                turn.append(f"{m[1]}://{urllib.parse.quote(str(e['username']), safe='')}:{urllib.parse.quote(str(e['credential']), safe='')}@{m[2]}{m[3] or ''}")
    return stun, turn


def vereinbart(sdp):
    """(Sprache, Nummer), die die andere Seite von hier hören will, aus ihrer Antwort. None: Sie nimmt keinen Ton an."""
    for teil in re.split(r"(?m)^(?=m=)", sdp)[1:]:
        kopf = teil.split("\n")[0].split()
        if kopf[0] != "m=audio" or len(kopf) < 4 or kopf[1] == "0" or re.search(r"(?m)^a=(sendonly|inactive)\s*$", teil):
            continue
        namen = {n: w.upper() for n, w in re.findall(r"(?m)^a=rtpmap:(\d+) (\w+)/", teil)} | {"0": "PCMU", "8": "PCMA"}
        for n in kopf[3:]:
            if namen.get(n) in SPRACHEN:
                return namen[n], int(n)
    return None


def mit_kennung(sdp, kennung):
    """Nennt im Angebot die Kennung des eigenen Tons. Sonst weiß die Gegenseite nicht, zu welcher Zeile er gehört, und verwirft ihn."""
    return re.sub(r"(?ms)(^m=audio.*?)(?=^m=|\Z)", lambda m: f"{m[1]}a=msid:rastona ton\r\na=ssrc:{kennung} cname:rastona\r\na=ssrc:{kennung} msid:rastona ton\r\n", sdp, count=1)


def rohr():
    """GStreamer oder None, wenn ein Teil davon fehlt"""
    try:
        import gi
        for n in ("Gst", "GstSdp", "GstWebRTC"):
            gi.require_version(n, "1.0")
        from gi.repository import GLib, Gst, GstSdp, GstWebRTC
        Gst.init(None)
    except (ImportError, ValueError):
        return None
    return (GLib, Gst, GstSdp, GstWebRTC) if all(Gst.ElementFactory.find(b) for b in BRAUCHT) else None


class Gespraech:
    def __init__(self, teile, sag):
        self.GLib, self.Gst, self.GstSdp, self.GstWebRTC = teile
        self.sag = sag
        self.schleife = self.GLib.MainLoop()
        self.leitung = self.netz = self.mund = self.mikrofon = self.ohr = None
        self.rest, self.wunsch, self.steht, self.folge = b"", False, False, 0
        self.kennung = int.from_bytes(os.urandom(4), "big")

    # ---- Aufbau
    def beginne(self, b):
        Gst = self.Gst
        self.leitung = Gst.Pipeline.new("gespraech")
        self.netz = n = Gst.ElementFactory.make("webrtcbin", "netz")
        n.set_property("bundle-policy", self.GstWebRTC.WebRTCBundlePolicy.MAX_BUNDLE)
        n.set_property("latency", 150)
        stun, turn = helfer((b.get("netz") or {}).get("iceServers"))
        if stun:
            n.set_property("stun-server", stun)
        self.leitung.add(n)
        for t in turn[:4]:
            n.emit("add-turn-server", t)
        n.connect("on-ice-candidate", lambda _n, zeile, k: k and self.sag("kandidat", candidate=k, sdpMLineIndex=zeile))
        n.connect("pad-added", self.ton_da)
        n.connect("notify::ice-connection-state", lambda *_: self.GLib.idle_add(self.lage))
        bus = self.leitung.get_bus()
        bus.add_signal_watch()
        bus.connect("message::error", lambda _b, m: self.ende(m.parse_error()[0].message))
        # Erst Ton in beide Richtungen, dann das Bild: genau wie die Seite von Home Assistant, darauf sind Kameras eingerichtet.
        self.mund = Gst.ElementFactory.make("appsrc", "mund")
        for k, v in (("is-live", True), ("format", Gst.Format.TIME), ("do-timestamp", True)):
            self.mund.set_property(k, v)
        angebot = Gst.Caps.from_string("; ".join(f"application/x-rtp,media=audio,encoding-name={n},clock-rate={t},payload={nr}" + (",encoding-params=(string)2" if n == "OPUS" else "") for n, (nr, t, _a, _b) in SPRACHEN.items()))
        self.leitung.add(self.mund)
        richtung = self.GstWebRTC.WebRTCRTPTransceiverDirection
        eingang = n.request_pad_simple("sink_%u")
        self.mund.get_static_pad("src").link(eingang)
        ton = eingang.get_property("transceiver")
        ton.set_property("direction", richtung.SENDRECV)
        ton.set_property("codec-preferences", angebot)
        n.emit("add-transceiver", richtung.RECVONLY, Gst.Caps.from_string("application/x-rtp,media=video,encoding-name=H264,clock-rate=90000,payload=96,packetization-mode=(string)1,profile-level-id=(string)42e01f;"
                                                                            "application/x-rtp,media=video,encoding-name=H265,clock-rate=90000,payload=98;application/x-rtp,media=video,encoding-name=VP8,clock-rate=90000,payload=100"))
        self.leitung.set_state(Gst.State.READY)
        if b.get("kanal"):
            n.emit("create-data-channel", str(b["kanal"]), None)
        self.leitung.set_state(Gst.State.PLAYING)
        n.emit("create-offer", None, Gst.Promise.new_with_change_func(self.angebot_da, None))

    def angebot_da(self, zusage, *_):
        antwort = zusage.get_reply()
        angebot = antwort.get_value("offer") if antwort and antwort.has_field("offer") else None
        if not angebot:
            return self.GLib.idle_add(self.ende, "angebot")
        self.netz.emit("set-local-description", angebot, self.Gst.Promise.new())
        self.sag("angebot", sdp=mit_kennung(angebot.sdp.as_text(), self.kennung))

    def antwort(self, sdp):
        ergebnis, nachricht = self.GstSdp.SDPMessage.new_from_text(sdp)
        wahl = vereinbart(sdp)
        if ergebnis != self.GstSdp.SDPResult.OK or not wahl:
            return self.ende("kein-ton")
        self.sprache, self.nummer = wahl
        self.netz.emit("set-remote-description", self.GstWebRTC.WebRTCSessionDescription.new(self.GstWebRTC.WebRTCSDPType.ANSWER, nachricht), self.Gst.Promise.new())

    def lage(self):
        z = self.GstWebRTC.WebRTCICEConnectionState
        jetzt = self.netz.get_property("ice-connection-state")
        if jetzt in (z.CONNECTED, z.COMPLETED) and not self.steht:
            self.steht = True
            self.sag("steht")
            self.stelle()
        elif jetzt in (z.FAILED, z.CLOSED):
            self.ende("frist")

    # ---- Hören
    def ton_da(self, _netz, ausgang):
        if ausgang.get_direction() != self.Gst.PadDirection.SRC:
            return
        was = ausgang.get_current_caps() or ausgang.query_caps(None)
        name = was.get_structure(0).get_string("encoding-name") if was.get_size() else ""
        if (name or "").upper() in SPRACHEN and not self.ohr:
            b = self.Gst.parse_bin_from_description(f"queue ! {SPRACHEN[name.upper()][3]} ! audioconvert ! audioresample ! volume name=laut ! pulsesink client-name=Rastona buffer-time=100000", True)
            self.ohr = b.get_by_name("laut")
            self.ohr.set_property("mute", self.wunsch)
        else:               # Das Bild zeigt schon das Widget.
            b = self.Gst.parse_bin_from_description("queue ! fakesink sync=false", True)
        self.leitung.add(b)
        b.sync_state_with_parent()
        ausgang.link(b.get_static_pad("sink"))

    # ---- Sprechen
    def reden(self, an):
        self.wunsch = bool(an)
        self.stelle()

    def stelle(self):
        if self.ohr:
            self.ohr.set_property("mute", self.wunsch)
        if self.wunsch and self.steht and not self.mikrofon:
            self.oeffne_mikrofon()
        elif not self.wunsch and self.mikrofon:
            self.mikrofon.set_state(self.Gst.State.NULL)
            self.mikrofon = None
            self.sag("redet", an=False)

    def oeffne_mikrofon(self):
        Gst = self.Gst
        _nr, takt, hin, _her = SPRACHEN[self.sprache]
        m = self.mikrofon = Gst.parse_launch(f"pulsesrc client-name=Rastona buffer-time=100000 latency-time=20000 ! audioconvert ! audioresample ! audio/x-raw,rate={takt},channels=1 ! level interval=200000000 ! {hin} name=paket pt={self.nummer} ssrc={self.kennung} seqnum-offset={self.folge} "
                                             f"! appsink name=aus emit-signals=true sync=false max-buffers=50 drop=true")
        m.get_by_name("aus").connect("new-sample", self.stueck)
        bus = m.get_bus()
        bus.add_signal_watch()
        bus.connect("message::element", lambda _b, x: x.get_structure().get_name() == "level" and self.sag("pegel", wert=self.pegel(x.get_structure())))
        bus.connect("message::error", lambda _b, _m: self.ende("", "mikrofon"))
        m.set_state(Gst.State.PLAYING)
        self.sag("redet", an=True)

    def stueck(self, senke):
        s = senke.emit("pull-sample")
        if s and self.mikrofon:
            daten = s.get_buffer().extract_dup(0, s.get_buffer().get_size())
            self.folge = (int.from_bytes(daten[2:4], "big") + 1) % 65536
            if self.mund.get_property("caps") is None:
                self.mund.set_property("caps", s.get_caps())
            self.mund.emit("push-buffer", self.Gst.Buffer.new_wrapped(daten))
        return self.Gst.FlowReturn.OK

    @staticmethod
    def pegel(s):
        """0 bis 100 für die Anzeige; -60 dB und leiser ist Stille"""
        m = re.search(r"rms=\(\w+\)[<{]\s*(-?[\d.]+(?:e[+-]?\d+)?|-inf)", s.to_string())
        return 0 if not m or m[1] == "-inf" else max(0, min(100, round((float(m[1]) + 60) * 100 / 50)))

    # ---- Ablauf
    def ende(self, grund="", art="weg"):
        if self.schleife:
            self.sag(art, grund=str(grund)[:200])
            self.schliesse()

    def schliesse(self):
        for p in (self.mikrofon, self.leitung):
            if p:
                p.set_state(self.Gst.State.NULL)
        if self.schleife:
            self.schleife.quit()
        self.schleife = None

    def befehl(self, b):
        was = b.get("tu")
        if was == "an":
            self.beginne(b)
        elif was == "antwort":
            self.antwort(str(b.get("sdp") or ""))
        elif was == "kandidat":
            k = b.get("kandidat") or {}
            if self.netz and isinstance(k.get("candidate"), str) and k["candidate"]:
                zeile = k.get("sdpMLineIndex")
                self.netz.emit("add-ice-candidate", zeile if isinstance(zeile, int) else 0, k["candidate"])
        elif was == "reden":
            self.reden(b.get("an"))

    def lies(self, eingang, _lage):
        neu = os.read(eingang, 1 << 16)
        if not neu:
            self.schliesse()
            return False
        *zeilen, self.rest = (self.rest + neu).split(b"\n")
        for z in filter(None, zeilen):
            if self.schleife:
                self.befehl(json.loads(z))
        return self.schleife is not None

    def laufe(self, eingang):
        schleife = self.schleife
        self.GLib.io_add_watch(eingang, self.GLib.PRIORITY_DEFAULT, self.GLib.IOCondition.IN | self.GLib.IOCondition.HUP, self.lies)
        self.GLib.timeout_add_seconds(25, lambda: self.steht or self.ende("frist") or False)
        schleife.run()


def main():
    def sag(art, **mehr):
        os.write(1, (json.dumps({"was": art, **mehr}, ensure_ascii=False) + "\n").encode())
    teile = rohr()
    if not teile:
        return sag("fehlt")
    sag("bereit")
    if sys.argv[1:] != ["pruefe"]:
        Gespraech(teile, sag).laufe(sys.stdin.fileno())


if __name__ == "__main__":
    main()
