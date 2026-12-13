"""Anri con interfaccia grafica (Qt): sfera animata, chat, scrittura e ricordi.

Avvio:  python gui.py
        python gui.py --demo                       conversazione finta, senza modelli
        python gui.py --demo --screenshot foto.png [--ricordi]   salva uno screenshot

La finestra (Qt) vive nel thread principale; il motore (Assistente) in un thread
separato, altrimenti la finestra si bloccherebbe mentre Anri ascolta. Il motore
manda gli eventi con un "segnale" Qt: Qt li consegna da solo al thread della
finestra (connessione "queued"), che è l'unico autorizzato a modificarla.
"""

import ctypes
import math
import sys
import tempfile
import threading
import time
from pathlib import Path

from PySide6.QtCore import (
    QEasingCurve,
    QObject,
    QPoint,
    QPointF,
    QPropertyAnimation,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QIcon,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from anri import assistente as a

# ---------------------------------------------------------------- Stile

NOTTE = "#06080e"
NOTTE_2 = "#0c111c"
TESTO = "#e6ebf2"
TESTO_2 = "#9aa6b8"
TESTO_3 = "#5b6678"
VETRO = "rgba(255,255,255,0.05)"
VETRO_BORDO = "rgba(255,255,255,0.09)"
AMBRA = "#f59e0b"
FONT = "Segoe UI Variable Text"
FONT_TITOLO = "Bahnschrift"
FONT_MONO = "Cascadia Code"

# Per ogni stato: colori della sfera (centro, bordo, alone), quanto si deforma,
# quanto è veloce, quanto è grande, e la didascalia sotto
ASPETTO = {
    a.CARICAMENTO: ("#94a3b8", "#334155", "#475569", 0.25, 0.5, 0.82, "Mi sto svegliando"),
    a.CALIBRAZIONE: ("#94a3b8", "#334155", "#64748b", 0.25, 0.5, 0.85, "Silenzio un attimo, ascolto la stanza"),
    a.IN_ATTESA: ("#5eead4", "#0f766e", "#14b8a6", 0.35, 0.6, 0.9, "Chiamami: «Anri»"),
    a.CONVERSAZIONE: ("#a5f3fc", "#0891b2", "#22d3ee", 0.65, 1.1, 1.0, "Ti ascolto"),
    a.PENSA: ("#ddd6fe", "#5b21b6", "#8b5cf6", 0.5, 1.6, 0.94, "Ci penso"),
    a.PARLA: ("#99f6e4", "#0e7490", "#2dd4bf", 1.0, 2.3, 1.03, "Parlo · interrompimi quando vuoi"),
    a.IN_PAUSA: ("#fcd34d", "#92400e", "#f59e0b", 0.12, 0.3, 0.84, "Microfono spento"),
    a.SPENTA: ("#475569", "#1e293b", "#334155", 0.0, 0.2, 0.8, "Spenta"),
}  # fmt: skip


def font(
    famiglia: str, punti: float, peso: QFont.Weight = QFont.Weight.Normal, spaziatura: float = 0
) -> QFont:
    f = QFont(famiglia)
    f.setPointSizeF(punti)
    f.setWeight(peso)
    if spaziatura:
        f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spaziatura)
    return f


def mescola(c1: QColor, c2: QColor, t: float) -> QColor:
    """Il colore a metà strada tra c1 e c2 (t=0 -> c1, t=1 -> c2)."""
    return QColor.fromRgbF(
        c1.redF() + (c2.redF() - c1.redF()) * t,
        c1.greenF() + (c2.greenF() - c1.greenF()) * t,
        c1.blueF() + (c2.blueF() - c1.blueF()) * t,
    )


def trasparente(colore: QColor, alfa: float) -> QColor:
    c = QColor(colore)
    c.setAlphaF(max(0.0, min(1.0, alfa)))
    return c


# ---------------------------------------------------------------- Icone


def icona(nome: str, colore: str, barrata: bool = False, lato: int = 40) -> QIcon:
    """Disegna un'icona al tratto (niente file immagine: solo linee e curve)."""
    pixmap = QPixmap(lato, lato)
    pixmap.fill(Qt.GlobalColor.transparent)
    p = QPainter(pixmap)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(lato / 24, lato / 24)  # le icone sono disegnate su una griglia 24x24
    penna = QPen(
        QColor(colore),
        1.7,
        Qt.PenStyle.SolidLine,
        Qt.PenCapStyle.RoundCap,
        Qt.PenJoinStyle.RoundJoin,
    )
    p.setPen(penna)
    path = QPainterPath()
    if nome == "microfono":
        path.addRoundedRect(9, 3, 6, 11, 3, 3)
        path.moveTo(5, 11)
        path.cubicTo(5, 15, 8, 18, 12, 18)
        path.cubicTo(16, 18, 19, 15, 19, 11)
        path.moveTo(12, 18)
        path.lineTo(12, 21)
    elif nome == "voce":
        path.moveTo(4, 9)
        path.lineTo(8, 9)
        path.lineTo(13, 5)
        path.lineTo(13, 19)
        path.lineTo(8, 15)
        path.lineTo(4, 15)
        path.closeSubpath()
        path.moveTo(16.5, 8.5)
        path.quadTo(19.5, 12, 16.5, 15.5)
    elif nome == "ricordi":
        path.moveTo(6.5, 3.5)
        path.lineTo(17.5, 3.5)
        path.lineTo(17.5, 20.5)
        path.lineTo(12, 16.5)
        path.lineTo(6.5, 20.5)
        path.closeSubpath()
    elif nome == "chiudi":
        path.moveTo(7, 7)
        path.lineTo(17, 17)
        path.moveTo(17, 7)
        path.lineTo(7, 17)
    elif nome == "invia":
        p.setPen(
            QPen(
                QColor(colore),
                2.3,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
        )
        path.moveTo(5, 12)
        path.lineTo(18, 12)
        path.moveTo(13, 6.5)
        path.lineTo(18.5, 12)
        path.lineTo(13, 17.5)
    p.drawPath(path)
    if barrata:
        p.drawLine(QPointF(4, 4), QPointF(20, 20))
    p.end()
    return QIcon(pixmap)


# ---------------------------------------------------------------- La sfera


class Sfera(QWidget):
    """Una forma organica luminosa che respira, si deforma e cambia colore con lo stato.

    Ogni 16 ms (60 fotogrammi al secondo) i parametri attuali si avvicinano a
    quelli dello stato richiesto: così i cambi di stato sono sfumati, non a scatti.
    """

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumHeight(290)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        centro, bordo, alone, energia, velocita, scala, _ = ASPETTO[a.CARICAMENTO]
        self.centro, self.bordo, self.alone = QColor(centro), QColor(bordo), QColor(alone)
        self.energia, self.velocita, self.scala = energia, velocita, scala
        self.obiettivo = ASPETTO[a.CARICAMENTO]
        self.pensa = 0.0  # 0..1: quanto sono visibili le particelle in orbita
        self.parla = 0.0  # 0..1: quanto sono visibili le onde
        self.stato = a.CARICAMENTO
        self.fase = 0.0  # avanza più o meno veloce a seconda dello stato
        self.onde: list[float] = []  # istanti di nascita delle onde
        self.ultimo = time.monotonic()
        self.timer = QTimer(self, interval=16, timeout=self._avanza)
        self.timer.start()

    def imposta(self, stato: str) -> None:
        self.stato = stato
        self.obiettivo = ASPETTO.get(stato, ASPETTO[a.IN_ATTESA])

    def _avanza(self) -> None:
        adesso = time.monotonic()
        dt, self.ultimo = min(adesso - self.ultimo, 0.05), adesso
        k = 1 - math.exp(-dt * 3.5)  # quanto avvicinarsi all'obiettivo in questo fotogramma
        centro, bordo, alone, energia, velocita, scala, _ = self.obiettivo
        self.centro = mescola(self.centro, QColor(centro), k)
        self.bordo = mescola(self.bordo, QColor(bordo), k)
        self.alone = mescola(self.alone, QColor(alone), k)
        self.energia += (energia - self.energia) * k
        self.velocita += (velocita - self.velocita) * k
        self.scala += (scala - self.scala) * k
        self.pensa += ((self.stato == a.PENSA) - self.pensa) * k
        self.parla += ((self.stato == a.PARLA) - self.parla) * k
        self.fase += dt * self.velocita
        if self.stato == a.PARLA and (not self.onde or adesso - self.onde[-1] > 0.75):
            self.onde.append(adesso)
        self.onde = [n for n in self.onde if adesso - n < 1.8]
        # Chiede a Qt di ridisegnare la finestra (per l'aurora) e quindi anche la sfera
        self.window().update()

    def paintEvent(self, _) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c = QPointF(self.width() / 2, self.height() / 2)
        t = self.fase
        respiro = (math.sin(t * 2.2) + 1) / 2
        raggio = min(self.width(), self.height()) * 0.25 * self.scala * (1 + 0.03 * respiro)

        # (L'aurora, l'alone grande e tenue, la disegna la finestra dietro a tutto:
        # disegnata qui verrebbe tagliata dai bordi della sfera, con un riquadro visibile)

        # 2. Onde che si allontanano quando parla
        adesso = time.monotonic()
        for nascita in self.onde:
            eta = (adesso - nascita) / 1.8
            r = raggio * (1.05 + eta * 0.9)
            p.setPen(QPen(trasparente(self.alone, (1 - eta) * 0.45 * self.parla), 1.6))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(c, r, r)

        # 3. Bagliore stretto intorno al corpo
        bagliore = QRadialGradient(c, raggio * 1.6)
        bagliore.setColorAt(0.55, trasparente(self.alone, 0.45))
        bagliore.setColorAt(1, trasparente(self.alone, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(bagliore)
        p.drawEllipse(c, raggio * 1.6, raggio * 1.6)

        # 4. Il corpo: due strati di "blob" deformati da onde sinusoidali sovrapposte
        for strato, (spostamento, opacita, ampiezza) in enumerate(
            ((0.0, 1.0, 1.0), (2.1, 0.45, 0.7))
        ):
            forma = self._blob(c, raggio * (1 - 0.06 * strato), t + spostamento, ampiezza)
            luce = QPointF(c.x() - raggio * 0.32, c.y() - raggio * 0.38)
            riempimento = QRadialGradient(luce, raggio * 1.75)
            riempimento.setColorAt(0, self.centro)
            riempimento.setColorAt(0.55, mescola(self.centro, self.bordo, 0.65))
            riempimento.setColorAt(1, self.bordo)
            p.setOpacity(opacita)
            p.setBrush(riempimento)
            p.drawPath(forma)
        p.setOpacity(1)

        # 5. Riflesso di luce in alto a sinistra
        riflesso = QRadialGradient(
            QPointF(c.x() - raggio * 0.35, c.y() - raggio * 0.42), raggio * 0.6
        )
        riflesso.setColorAt(0, QColor(255, 255, 255, 70))
        riflesso.setColorAt(1, QColor(255, 255, 255, 0))
        p.setBrush(riflesso)
        p.drawEllipse(c, raggio, raggio)

        # 6. Particelle in orbita quando pensa, con una scia
        if self.pensa > 0.01:
            for k in range(3):
                for scia in range(7):
                    angolo = t * 2.4 + k * 2 * math.pi / 3 - scia * 0.09
                    pos = QPointF(
                        c.x() + math.cos(angolo) * raggio * 1.38,
                        c.y() + math.sin(angolo) * raggio * 1.38,
                    )
                    p.setBrush(trasparente(QColor("#ede9fe"), self.pensa * (1 - scia / 7) * 0.9))
                    p.drawEllipse(pos, 2.6 - scia * 0.25, 2.6 - scia * 0.25)
        p.end()

    def _blob(self, c: QPointF, raggio: float, t: float, ampiezza: float) -> QPainterPath:
        """Un cerchio "molle": il raggio varia con l'angolo seguendo tre onde diverse."""
        path = QPainterPath()
        punti = 120
        for i in range(punti + 1):
            th = 2 * math.pi * i / punti
            onda = (
                math.sin(3 * th + t * 1.3)
                + 0.7 * math.sin(5 * th - t * 1.9)
                + 0.5 * math.sin(2 * th + t * 0.8)
            )
            r = raggio * (1 + 0.045 * self.energia * ampiezza * onda)
            punto = QPointF(c.x() + math.cos(th) * r, c.y() + math.sin(th) * r)
            path.moveTo(punto) if i == 0 else path.lineTo(punto)
        return path


# ---------------------------------------------------------------- Chat


def comparsa(widget: QWidget, durata: int = 450) -> None:
    """Fa comparire un widget con una dissolvenza."""
    effetto = QGraphicsOpacityEffect(widget)
    widget.setGraphicsEffect(effetto)
    animazione = QPropertyAnimation(effetto, b"opacity", widget)
    animazione.setDuration(durata)
    animazione.setStartValue(0.0)
    animazione.setEndValue(1.0)
    animazione.setEasingCurve(QEasingCurve.Type.OutCubic)
    animazione.finished.connect(lambda: widget.setGraphicsEffect(None))  # evita testo sfocato
    animazione.start()


class Chat(QScrollArea):
    """La conversazione: messaggi tuoi a destra, di Anri a sinistra, etichette in mezzo."""

    def __init__(self) -> None:
        super().__init__()
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setStyleSheet("background: transparent;")
        contenuto = QWidget()
        self.colonna = QVBoxLayout(contenuto)
        self.colonna.setContentsMargins(22, 8, 22, 8)
        self.colonna.setSpacing(12)
        self.colonna.addStretch()  # spinge i messaggi in basso, come in una chat
        self.setWidget(contenuto)
        self.risposta: QLabel | None = None  # la risposta di Anri in costruzione
        # Bolle ed etichette: (widget, larghezza massima in % della chat, larghezza del testo)
        self.dimensionati: list[tuple[QLabel, float, int]] = []
        # Quando arriva un messaggio nuovo, scorri in fondo
        self.verticalScrollBar().rangeChanged.connect(
            lambda _, massimo: self.verticalScrollBar().setValue(massimo)
        )
        self.sfumatura = Sfumatura(self)

    def _aggiungi(
        self, widget: QLabel, lato: str, larghezza_max: float = 0, testo: str = "", margini: int = 0
    ) -> None:
        """Aggiunge un messaggio. lato: "tutta" la larghezza, "sinistra" o "destra".

        Per allineare si usa una riga con uno spazio elastico (stretch) dal lato
        opposto. Un'etichetta che va a capo, però, sceglierebbe da sola una
        larghezza stretta: le diamo come minimo la larghezza naturale del testo
        (senza superare `larghezza_max`), così va a capo solo quando serve.
        """
        if lato == "tutta":
            contenitore = widget
        else:
            contenitore = QWidget()
            riga = QHBoxLayout(contenitore)
            riga.setContentsMargins(0, 0, 0, 0)
            if lato == "destra":
                riga.addStretch(1)
            riga.addWidget(widget)
            if lato == "sinistra":
                riga.addStretch(1)
        if larghezza_max:
            naturale = widget.fontMetrics().horizontalAdvance(testo) + margini
            self.dimensionati.append((widget, larghezza_max, naturale))
            self._dimensiona(widget, larghezza_max, naturale)
        self.colonna.addWidget(contenitore)
        comparsa(contenitore)

    def _dimensiona(self, widget: QLabel, frazione: float, naturale: int) -> None:
        massima = int(self.viewport().width() * frazione)
        widget.setMaximumWidth(massima)
        widget.setMinimumWidth(min(naturale, massima))

    def resizeEvent(self, evento) -> None:
        super().resizeEvent(evento)
        for widget, frazione, naturale in self.dimensionati:
            self._dimensiona(widget, frazione, naturale)
        self.sfumatura.setGeometry(0, 0, self.width(), 34)

    def tu(self, testo: str) -> None:
        etichetta = self._etichetta(testo, 15)
        etichetta.setStyleSheet(
            f"background: {VETRO}; border: 1px solid {VETRO_BORDO}; color: {TESTO};"
            "border-radius: 16px; border-bottom-right-radius: 5px; padding: 9px 15px;"
        )
        self._aggiungi(etichetta, "destra", 0.8, testo, margini=44)

    def anri(self, frase: str, accento: QColor) -> None:
        if self.risposta is None:
            self.risposta = self._etichetta(frase, 15.5)
            self.risposta.setStyleSheet(
                f"color: {TESTO}; padding: 1px 0 1px 14px; background: transparent;"
                f"border-left: 2px solid rgba({accento.red()},{accento.green()},{accento.blue()},150);"
            )
            self._aggiungi(self.risposta, "tutta")
        else:
            self.risposta.setText(f"{self.risposta.text()} {frase}")

    def fine_risposta(self) -> None:
        self.risposta = None

    def sottovoce(self, testo: str) -> None:
        etichetta = self._etichetta(testo, 12)
        etichetta.setStyleSheet(f"color: {TESTO_3}; font-style: italic; background: transparent;")
        etichetta.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._aggiungi(etichetta, "tutta")

    def chip(self, testo: str, colore: str) -> None:
        # Una cornice con dentro l'etichetta: le QLabel non arrotondano sempre gli angoli
        cornice = QFrame()
        cornice.setObjectName("chip")
        cornice.setStyleSheet(
            # raggio <= metà dell'altezza, altrimenti Qt lo ignora e fa gli angoli squadrati
            f"QFrame#chip {{ border: 1px solid {VETRO_BORDO}; border-radius: 10px;"
            " background: rgba(255,255,255,0.025); }"
        )
        riga = QHBoxLayout(cornice)
        riga.setContentsMargins(10, 3, 12, 3)
        etichetta = QLabel(f"<span style='color:{colore}'>●</span>&nbsp;&nbsp;{testo}")
        etichetta.setWordWrap(True)  # un'etichetta lunga va a capo invece di allargare la finestra
        etichetta.setFont(font(FONT_MONO, 9.5))
        etichetta.setStyleSheet(f"color: {TESTO_2}; background: transparent; border: none;")
        riga.addWidget(etichetta)
        cornice.setFont(etichetta.font())  # per misurare la larghezza del testo con il font giusto
        self._aggiungi(cornice, "sinistra", 0.9, f"●  {testo}", margini=36)

    def _etichetta(self, testo: str, punti: float) -> QLabel:
        etichetta = QLabel(testo)
        etichetta.setWordWrap(True)
        etichetta.setFont(font(FONT, punti))
        etichetta.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        return etichetta


class Sfumatura(QWidget):
    """Una sfumatura in cima alla chat: i messaggi vecchi svaniscono invece di essere tagliati."""

    def __init__(self, chat: QScrollArea) -> None:
        super().__init__(chat)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, _) -> None:
        # 1. Ridisegniamo in un'immagine lo sfondo della finestra in questo punto...
        immagine = QImage(self.size(), QImage.Format.Format_ARGB32_Premultiplied)
        immagine.fill(Qt.GlobalColor.transparent)
        q = QPainter(immagine)
        finestra = self.window()
        q.translate(-QPointF(self.mapTo(finestra, QPoint(0, 0))))
        finestra.disegna_sfondo(q)
        # 2. ...e lo rendiamo via via trasparente verso il basso ("DestinationIn" tiene
        #    l'immagine solo dove la sfumatura è opaca)
        q.resetTransform()
        q.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
        sfumatura = QLinearGradient(0, 0, 0, self.height())
        sfumatura.setColorAt(0, QColor(0, 0, 0, 255))
        sfumatura.setColorAt(1, QColor(0, 0, 0, 0))
        q.fillRect(immagine.rect(), sfumatura)
        q.end()
        p = QPainter(self)
        p.drawImage(0, 0, immagine)
        p.end()


# ---------------------------------------------------------------- Cassetto dei ricordi


class Cassetto(QWidget):
    """Pannello che scorre da destra con i ricordi di Anri, cancellabili uno a uno."""

    LARGHEZZA = 360

    def __init__(self, padre: QWidget, memoria) -> None:
        super().__init__(padre)
        self.memoria = memoria
        self.hide()
        # Velo scuro sul resto della finestra: cliccandolo il cassetto si chiude
        self.velo = QPushButton(self)
        self.velo.setStyleSheet("background: rgba(3,5,9,0.6); border: none;")
        self.velo.clicked.connect(self.chiudi)
        self.pannello = QFrame(self)
        self.pannello.setStyleSheet(
            f"QFrame#pannello {{ background: {NOTTE_2}; border-left: 1px solid {VETRO_BORDO}; }}"
        )
        self.pannello.setObjectName("pannello")
        colonna = QVBoxLayout(self.pannello)
        colonna.setContentsMargins(22, 20, 16, 18)
        testata = QHBoxLayout()
        titolo = QLabel("Cosa so di te")
        titolo.setFont(font(FONT_TITOLO, 14, QFont.Weight.Light, 0.8))
        titolo.setStyleSheet(f"color: {TESTO};")
        testata.addWidget(titolo)
        testata.addStretch()
        testata.addWidget(bottone_icona("chiudi", "Chiudi", self.chiudi))
        colonna.addLayout(testata)
        colonna.addSpacing(10)
        scorrimento = QScrollArea()
        scorrimento.setWidgetResizable(True)
        scorrimento.setFrameShape(QFrame.Shape.NoFrame)
        scorrimento.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scorrimento.setStyleSheet("background: transparent;")
        contenuto = QWidget()
        self.elenco = QVBoxLayout(contenuto)
        self.elenco.setContentsMargins(0, 0, 6, 0)
        self.elenco.setSpacing(8)
        scorrimento.setWidget(contenuto)
        colonna.addWidget(scorrimento, 1)
        nota = QLabel(
            "I ricordi restano solo su questo PC.\nPer aggiungerne uno: «Anri, ricordati che…»"
        )
        nota.setFont(font(FONT, 9))
        nota.setStyleSheet(f"color: {TESTO_3};")
        colonna.addWidget(nota)

    def apri(self) -> None:
        self._aggiorna()
        self.setGeometry(self.parent().rect())
        self.velo.setGeometry(self.rect())
        larghezza = min(self.LARGHEZZA, int(self.width() * 0.88))
        self.pannello.setGeometry(self.width(), 0, larghezza, self.height())
        self.show()
        self.raise_()
        self._scorri(QPoint(self.width() - larghezza, 0))

    def chiudi(self) -> None:
        animazione = self._scorri(QPoint(self.width(), 0))
        animazione.finished.connect(self.hide)

    def _scorri(self, arrivo: QPoint) -> QPropertyAnimation:
        self.animazione = QPropertyAnimation(self.pannello, b"pos", self)
        self.animazione.setDuration(380)
        self.animazione.setEndValue(arrivo)
        self.animazione.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.animazione.start()
        return self.animazione

    def _aggiorna(self) -> None:
        while self.elenco.count():
            vecchio = self.elenco.takeAt(0).widget()
            if vecchio:
                vecchio.deleteLater()
        ricordi = self.memoria.ricordi()
        for ricordo in ricordi:
            self.elenco.addWidget(self._scheda(ricordo))
        if not ricordi:
            vuoto = QLabel("Ancora niente.")
            vuoto.setAlignment(Qt.AlignmentFlag.AlignCenter)
            vuoto.setStyleSheet(
                f"color: {TESTO_3}; border: 1px dashed {VETRO_BORDO}; border-radius: 14px; padding: 16px;"
            )
            self.elenco.addWidget(vuoto)
        self.elenco.addStretch()

    def _scheda(self, ricordo: str) -> QFrame:
        scheda = QFrame()
        scheda.setObjectName("scheda")
        scheda.setStyleSheet(
            f"QFrame#scheda {{ background: {VETRO}; border: 1px solid {VETRO_BORDO}; border-radius: 14px; }}"
        )
        riga = QHBoxLayout(scheda)
        riga.setContentsMargins(14, 8, 6, 8)
        testo = QLabel(ricordo)
        testo.setWordWrap(True)
        testo.setFont(font(FONT, 10.5))
        testo.setStyleSheet(f"color: {TESTO}; background: transparent;")
        riga.addWidget(testo, 1)
        riga.addWidget(
            bottone_icona("chiudi", "Dimentica", lambda: self._dimentica(ricordo), lato=28)
        )
        return scheda

    def _dimentica(self, ricordo: str) -> None:
        self.memoria.dimentica(ricordo)
        self._aggiorna()


def bottone_icona(
    nome: str, suggerimento: str, azione, lato: int = 36, attivabile: bool = False
) -> QToolButton:
    bottone = QToolButton()
    bottone.setIcon(icona(nome, TESTO_2))
    bottone.setIconSize(
        bottone.iconSize().scaled(
            int(lato * 0.53), int(lato * 0.53), Qt.AspectRatioMode.KeepAspectRatio
        )
    )
    bottone.setFixedSize(lato, lato)
    bottone.setToolTip(suggerimento)
    bottone.setCursor(Qt.CursorShape.PointingHandCursor)
    bottone.setCheckable(attivabile)
    bottone.setStyleSheet(
        f"QToolButton {{ border: none; border-radius: {lato // 2}px; background: transparent; }}"
        f"QToolButton:hover {{ background: {VETRO}; }}"
    )
    bottone.clicked.connect(azione)
    return bottone


# ---------------------------------------------------------------- Finestra


class Ponte(QObject):
    """Porta gli eventi dal thread del motore al thread della finestra."""

    evento = Signal(str, str)


class Finestra(QWidget):
    def __init__(self, demo: bool = False) -> None:
        super().__init__()
        self.setWindowTitle("Anri")
        self.resize(470, 820)
        self.setMinimumSize(400, 640)
        self.setStyleSheet(
            f"QToolTip {{ color: {TESTO}; background: {NOTTE_2}; border: 1px solid {VETRO_BORDO}; }}"
        )
        self.pronta = False
        self.chiusura_confermata = False
        self.demo = demo

        from anri.tools import ricordi  # la stessa memoria usata dal motore

        if demo:  # memoria finta, per non toccare quella vera
            from anri.memoria import Memoria

            ricordi.MEMORIA = Memoria(Path(tempfile.mkdtemp()) / "memoria.json")
            for r in ("Studia ingegneria informatica", "Il suo colore preferito è il verde"):
                ricordi.MEMORIA.aggiungi(r)
        self.memoria = ricordi.MEMORIA

        self._costruisci()
        self.ponte = Ponte()
        self.ponte.evento.connect(self._gestisci, Qt.ConnectionType.QueuedConnection)

        if demo:
            self.anri = None
            self._passi_demo = list(PASSI_DEMO)
            QTimer.singleShot(400, self._prossimo_passo_demo)
        else:
            self.anri = a.Assistente(on_evento=self.ponte.evento.emit)
            self.thread_motore = threading.Thread(target=self._avvia_motore, daemon=True)
            self.thread_motore.start()

    # --- Costruzione ---

    def _costruisci(self) -> None:
        colonna = QVBoxLayout(self)
        colonna.setContentsMargins(0, 0, 0, 0)
        colonna.setSpacing(0)

        barra = QHBoxLayout()
        barra.setContentsMargins(24, 14, 16, 0)
        marchio = QLabel("anri")
        marchio.setFont(font(FONT_TITOLO, 14, QFont.Weight.Light, 7))
        marchio.setStyleSheet(f"color: {TESTO_2};")
        barra.addWidget(marchio)
        barra.addStretch()
        self.btn_microfono = bottone_icona(
            "microfono", "Microfono acceso", self._cambia_microfono, attivabile=True
        )
        self.btn_voce = bottone_icona("voce", "Voce accesa", self._cambia_voce, attivabile=True)
        for bottone in (self.btn_microfono, self.btn_voce):
            bottone.setChecked(True)
            barra.addWidget(bottone)
        barra.addWidget(bottone_icona("ricordi", "Cosa sa Anri di te", self._apri_ricordi))
        colonna.addLayout(barra)

        self.sfera = Sfera()
        colonna.addWidget(self.sfera)
        self.didascalia = QLabel(ASPETTO[a.CARICAMENTO][6].upper())
        self.didascalia.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.didascalia.setFont(font(FONT_TITOLO, 9.5, QFont.Weight.Normal, 2.2))
        self.didascalia.setStyleSheet(f"color: {TESTO_2};")
        colonna.addWidget(self.didascalia)
        colonna.addSpacing(6)

        self.chat = Chat()
        colonna.addWidget(self.chat, 1)

        self.barra_scrittura = QFrame()
        self.barra_scrittura.setObjectName("scrittura")
        riga = QHBoxLayout(self.barra_scrittura)
        riga.setContentsMargins(18, 6, 6, 6)
        self.campo = QLineEdit()
        self.campo.setPlaceholderText("Scrivi ad Anri…")
        self.campo.setFont(font(FONT, 11))
        self.campo.setStyleSheet(f"border: none; background: transparent; color: {TESTO};")
        self.campo.returnPressed.connect(self._invia)
        riga.addWidget(self.campo, 1)
        self.btn_invia = QPushButton()
        self.btn_invia.setIcon(icona("invia", NOTTE))
        self.btn_invia.setFixedSize(38, 38)
        self.btn_invia.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_invia.setToolTip("Invia")
        self.btn_invia.clicked.connect(self._invia)
        riga.addWidget(self.btn_invia)
        colonna.addWidget(self.barra_scrittura)
        colonna.setContentsMargins(0, 0, 0, 0)
        self.barra_scrittura.setContentsMargins(0, 0, 0, 0)
        contorno = QVBoxLayout()
        contorno.setContentsMargins(18, 8, 18, 18)
        colonna.removeWidget(self.barra_scrittura)
        contorno.addWidget(self.barra_scrittura)
        colonna.addLayout(contorno)
        self._colora_scrittura(QColor(ASPETTO[a.IN_ATTESA][2]))
        self._abilita_scrittura(False)

        self.cassetto = Cassetto(self, self.memoria)

    def _colora_scrittura(self, accento: QColor) -> None:
        self.accento = accento
        self.barra_scrittura.setStyleSheet(
            f"QFrame#scrittura {{ background: rgba(255,255,255,0.04); border: 1px solid {VETRO_BORDO};"
            " border-radius: 25px; }"
            f"QFrame#scrittura:focus-within {{ border-color: {accento.name()}; }}"
        )
        self.btn_invia.setStyleSheet(
            f"QPushButton {{ background: {accento.name()}; border: none; border-radius: 19px; }}"
            f"QPushButton:hover {{ background: {accento.lighter(115).name()}; }}"
            "QPushButton:disabled { background: #1f2937; }"
        )

    # --- Eventi dal motore ---

    def _gestisci(self, tipo: str, testo: str) -> None:
        if tipo == a.STATO:
            self.sfera.imposta(testo)
            self._cambia_didascalia(ASPETTO.get(testo, ASPETTO[a.IN_ATTESA])[6])
            if testo in ASPETTO and testo not in (a.CARICAMENTO, a.CALIBRAZIONE, a.SPENTA):
                self._colora_scrittura(QColor(ASPETTO[testo][2]))
            if testo in (a.IN_ATTESA, a.CONVERSAZIONE, a.IN_PAUSA) and not self.pronta:
                self.pronta = True
                self._abilita_scrittura(True)
        elif tipo == a.TU:
            self.chat.tu(testo)
        elif tipo == a.ANRI:
            self.chat.anri(testo, self.accento)
        elif tipo == a.FINE_RISPOSTA:
            self.chat.fine_risposta()
        elif tipo == a.IGNORATO:
            self.chat.sottovoce(f"sentito: «{testo}»")
        elif tipo == a.STRUMENTO:
            self.chat.chip(descrivi_strumento(testo), self.accento.name())
        elif tipo == a.INTERROTTA:
            self.chat.sottovoce("— interrotta")
        elif tipo == a.RICORDI:
            self.chat.chip(f"memorizzato · {testo}", "#a78bfa")
        elif tipo == a.ERRORE:
            self.chat.chip(testo, "#f87171")

    def _cambia_didascalia(self, testo: str) -> None:
        testo = testo.upper()
        if testo != self.didascalia.text():
            self.didascalia.setText(testo)
            comparsa(self.didascalia, 300)

    # --- Azioni dell'utente ---

    def _invia(self) -> None:
        testo = self.campo.text().strip()
        if not testo or not self.pronta:
            return
        self.campo.clear()
        if self.anri is None:  # demo
            self._gestisci(a.TU, testo)
            return
        threading.Thread(target=self._scrivi_al_motore, args=(testo,), daemon=True).start()

    def _scrivi_al_motore(self, testo: str) -> None:
        try:
            self.anri.scrivi(testo)
        except Exception as errore:
            self.ponte.evento.emit(a.ERRORE, f"Errore: {errore}")

    def _cambia_microfono(self) -> None:
        acceso = self.btn_microfono.isChecked()
        self.btn_microfono.setIcon(
            icona("microfono", TESTO_2 if acceso else AMBRA, barrata=not acceso)
        )
        self.btn_microfono.setToolTip("Microfono acceso" if acceso else "Microfono spento")
        if self.anri:
            self.anri.imposta_pausa(not acceso)
        elif self.demo:
            self._gestisci(a.STATO, a.IN_ATTESA if acceso else a.IN_PAUSA)

    def _cambia_voce(self) -> None:
        accesa = self.btn_voce.isChecked()
        self.btn_voce.setIcon(icona("voce", TESTO_2 if accesa else AMBRA, barrata=not accesa))
        self.btn_voce.setToolTip(
            "Voce accesa" if accesa else "Voce spenta: risponde solo per iscritto"
        )
        if self.anri:
            self.anri.voce_attiva = accesa

    def _apri_ricordi(self) -> None:
        self.cassetto.apri()

    def _abilita_scrittura(self, attiva: bool) -> None:
        self.campo.setEnabled(attiva)
        self.btn_invia.setEnabled(attiva)

    # --- Avvio e chiusura ---

    def _avvia_motore(self) -> None:
        try:
            self.anri.carica()
            self.anri.ciclo_vocale()
        except Exception as errore:
            self.ponte.evento.emit(a.ERRORE, f"Errore del motore: {errore}")
            self.ponte.evento.emit(a.STATO, a.SPENTA)

    def paintEvent(self, _) -> None:
        p = QPainter(self)
        self.disegna_sfondo(p)
        p.end()

    def disegna_sfondo(self, p: QPainter) -> None:
        """Lo sfondo: notte profonda, con un'aurora del colore della sfera dietro di lei.

        È un metodo a parte perché lo riusa anche la sfumatura in cima alla chat.
        """
        p.fillRect(self.rect(), QColor(NOTTE))
        centro = QPointF(self.sfera.mapTo(self, self.sfera.rect().center()))
        aurora = QRadialGradient(centro, self.width() * 0.95)
        aurora.setColorAt(0, trasparente(self.sfera.alone, 0.18))
        aurora.setColorAt(0.4, trasparente(self.sfera.alone, 0.06))
        aurora.setColorAt(1, trasparente(self.sfera.alone, 0))
        p.fillRect(self.rect(), aurora)

    def showEvent(self, evento) -> None:
        super().showEvent(evento)
        barra_del_titolo_scura(self)

    def resizeEvent(self, evento) -> None:
        super().resizeEvent(evento)
        if self.cassetto.isVisible():
            self.cassetto.apri()

    def closeEvent(self, evento) -> None:
        """Chiudendo: ferma il motore e aspetta che salvi i ricordi, poi chiude davvero."""
        if self.anri is None or self.chiusura_confermata or not self.thread_motore.is_alive():
            evento.accept()
            return
        evento.ignore()
        self.anri.ferma()
        self._cambia_didascalia("Salvo i ricordi e chiudo")
        self._abilita_scrittura(False)
        scadenza = time.monotonic() + 20

        def aspetta() -> None:
            if self.thread_motore.is_alive() and time.monotonic() < scadenza:
                QTimer.singleShot(100, aspetta)
            else:
                self.chiusura_confermata = True
                self.close()

        aspetta()

    # --- Demo ---

    def _prossimo_passo_demo(self) -> None:
        if self._passi_demo:
            self._gestisci(*self._passi_demo.pop(0))
            QTimer.singleShot(650, self._prossimo_passo_demo)


def descrivi_strumento(testo: str) -> str:
    """ "meteo(citta='Milano')" -> "meteo · Milano" """
    nome, _, argomenti = testo.partition("(")
    valori = [v.split("=", 1)[-1].strip(" '\")") for v in argomenti.rstrip(")").split(", ") if v]
    nomi = {"ora_e_data": "orologio", "apri_app": "apro", "imposta_timer": "timer",
            "ricorda": "memorizzo", "dimentica": "dimentico"}  # fmt: skip
    return " · ".join([nomi.get(nome, nome), *valori])


def barra_del_titolo_scura(finestra: QWidget) -> None:
    """Su Windows 11 colora di scuro la barra del titolo (di default è bianca)."""
    if sys.platform == "win32":
        scura = ctypes.c_int(1)
        DWMWA_USE_IMMERSIVE_DARK_MODE = 20
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            int(finestra.winId()),
            DWMWA_USE_IMMERSIVE_DARK_MODE,
            ctypes.byref(scura),
            ctypes.sizeof(scura),
        )


PASSI_DEMO = [
    (a.STATO, a.IN_ATTESA), (a.IGNORATO, "Che freddo oggi."),
    (a.TU, "Anri, che tempo fa a Milano?"), (a.STATO, a.PENSA),
    (a.STRUMENTO, "meteo(citta='Milano')"), (a.STATO, a.PARLA),
    (a.ANRI, "A Milano ci sono 8 gradi e il cielo è coperto."),
    (a.ANRI, "Meglio la giacca pesante!"), (a.FINE_RISPOSTA, ""),
    (a.STATO, a.CONVERSAZIONE), (a.TU, "Ricordati che venerdì ho l'esame di analisi."),
    (a.STATO, a.PENSA), (a.STRUMENTO, "ricorda(informazione=\"Ha l'esame di analisi venerdì 18 dicembre\")"),
    (a.STATO, a.PARLA), (a.ANRI, "Segnato."), (a.ANRI, "In bocca al lupo per venerdì!"),
    (a.FINE_RISPOSTA, ""), (a.STATO, a.CONVERSAZIONE),
]  # fmt: skip


def main() -> None:
    app = QApplication(sys.argv)
    finestra = Finestra(demo="--demo" in sys.argv)
    finestra.show()
    if "--screenshot" in sys.argv:  # aspetta la fine della demo, poi salva l'immagine
        percorso = sys.argv[sys.argv.index("--screenshot") + 1]

        def scatta() -> None:
            if "--ricordi" in sys.argv:
                finestra._apri_ricordi()
                QTimer.singleShot(600, lambda: (finestra.grab().save(percorso), app.quit()))
            else:
                finestra.grab().save(percorso)
                app.quit()

        QTimer.singleShot(650 * len(PASSI_DEMO) + 1500, scatta)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
