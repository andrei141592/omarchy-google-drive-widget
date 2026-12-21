import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Networking
import qs.Commons
import qs.Commons as Commons
import qs.Ui

BarWidget {
    id: root
    moduleName: "community.rclone"
    implicitWidth: button.implicitWidth
    implicitHeight: button.implicitHeight
    readonly property string home: Quickshell.env("HOME")
    readonly property string dir: home + "/.local/state/omarchy-rclone/"
    property bool popupOpen: false
    property double nextSync: -1
    property double freeBytes: -1
    property string errors: ""
    readonly property double last: Number(success.text.trim())
    readonly property string result: statusFile.text.trim()
    readonly property bool online: Networking.connectivity === NetworkConnectivity.Full
    readonly property string health: result === "running" ? "running" : !online ? "offline" : result === "failed" ? "failed" : nextSync === 0 ? "paused" : !last || clock.date.getTime() / 1000 - last > 1200 ? "late" : "ok"
    readonly property string mark: ({
            ok: "✓",
            running: "↻",
            failed: "×",
            offline: "−",
            late: "!",
            paused: "Ⅱ"
        })[health]
    Commons.Translations {
        id: tr
        directory: Qt.resolvedUrl("i18n")
    }
    Commons.WatchedFile {
        id: statusFile
        path: root.dir + "widget-status"
    }
    Commons.WatchedFile {
        id: success
        path: root.dir + "widget-success"
    }
    SystemClock {
        id: clock
        precision: SystemClock.Minutes
        onDateChanged: if (root.popupOpen || root.nextSync === 0)
            info.running = true
    }
    function close() {
        popupOpen = false;
    }
    function stamp(seconds) {
        if (!(seconds > 0))
            return "—";
        const d = new Date(seconds * 1000);
        return d.toLocaleString(Qt.locale(Commons.I18n.formatLocale), "dd MMM  HH:mm");
    }
    onResultChanged: if (popupOpen)
        info.running = true
    onPopupOpenChanged: if (popupOpen) {
        info.running = true;
        freeBytes = -1;
        if (online)
            quota.running = true;
    }
    Process {
        id: info
        command: [root.home + "/.config/omarchy/plugins/community.rclone/drive", "details"]
        stdout: StdioCollector {
            onStreamFinished: {
                const lines = text.trim().split("\n");
                root.nextSync = Number(lines.shift()) || 0;
                root.errors = lines.join("\n").slice(0, 275);
            }
        }
    }
    Process {
        id: quota
        command: ["/usr/bin/timeout", "12", root.home + "/.config/omarchy/plugins/community.rclone/drive", "quota"]
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    const n = JSON.parse(text).free;
                    if (Number.isSafeInteger(n) && n >= 0)
                        root.freeBytes = n;
                } catch (e) {
                    root.freeBytes = -1;
                }
            }
        }
    }
    WidgetButton {
        id: button
        bar: root.bar
        anchors.left: parent.left
        anchors.top: parent.top
        labelVisible: false
        hasVisualContent: true
        fixedWidth: root.vertical ? root.barSize : Style.bar.iconSlot
        fixedHeight: root.vertical ? Style.bar.iconSlot : root.barSize

        // Keep the circular cutout transparent on glass and wallpaper bars.
        Canvas {
            id: logo
            anchors.centerIn: parent
            width: Math.round(Style.bar.iconSize * 0.62) * 2
            height: width
            scale: button.pressScale
            antialiasing: true
            property color ink: button.foreground
            property string statusKey: root.health
            onInkChanged: requestPaint()
            onStatusKeyChanged: requestPaint()
            onPaint: {
                const c = getContext("2d")
                c.reset()
                c.scale(width / 17, height / 17)
                c.fillStyle = ink
                c.strokeStyle = ink
                c.beginPath()
                c.moveTo(0.6,10); c.lineTo(5.6,1.4); c.lineTo(8,5.6); c.lineTo(3.1,14.2); c.closePath()
                c.moveTo(6.6,1.4); c.lineTo(11.4,1.4); c.lineTo(16.3,10); c.lineTo(11.5,10); c.closePath()
                c.moveTo(6.1,10.9); c.lineTo(16,10.9); c.lineTo(13.8,14.6); c.lineTo(4,14.6); c.closePath()
                c.fill()
                c.globalCompositeOperation = "destination-out"
                c.beginPath()
                c.arc(13.8, 12.55, 4.65, 0, Math.PI * 2)
                c.fill()
                c.globalCompositeOperation = "source-over"
                c.lineWidth = 1.45
                c.lineCap = "round"
                c.lineJoin = "round"
                c.beginPath()
                switch (statusKey) {
                case "ok":
                    c.moveTo(11.25,12.65); c.lineTo(12.9,14.35); c.lineTo(16.4,10.55)
                    break
                case "failed":
                    c.moveTo(12,10.75); c.lineTo(15.6,14.35)
                    c.moveTo(12,14.35); c.lineTo(15.6,10.75)
                    break
                case "running":
                    c.arc(13.8,12.55,2.4,0.2,5.5)
                    c.lineTo(15.5,9.3); c.moveTo(15.5,10.85); c.lineTo(13.9,10.85)
                    break
                case "offline":
                    c.moveTo(11.65,12.55); c.lineTo(15.95,12.55)
                    break
                case "paused":
                    c.moveTo(12.5,10.6); c.lineTo(12.5,14.5)
                    c.moveTo(15.1,10.6); c.lineTo(15.1,14.5)
                    break
                default:
                    c.moveTo(13.8,9.9); c.lineTo(13.8,12.7)
                    c.moveTo(13.8,15.1); c.lineTo(13.8,15.2)
                }
                c.stroke()
            }
        }
        tooltipText: tr.t("tip").arg(tr.t(root.health))
        onPressed: root.popupOpen = !root.popupOpen
    }
    component LabelText: Text {
        textFormat: Text.PlainText
        color: Commons.Color.popups.text
        font.family: Style.font.family
        font.pixelSize: Style.font.body
        elide: Text.ElideRight
    }
    PopupCard {
        id: card
        anchorItem: root
        bar: root.bar
        owner: root
        open: root.popupOpen
        contentWidth: card.fittedContentWidth(Style.space(368))
        contentHeight: card.fittedContentHeight(stack.implicitHeight)
        Column {
            id: stack
            width: parent.width
            spacing: Style.space(10)
            LabelText {
                text: "󰊶  Google Drive"
                font.pixelSize: Style.font.subtitle
                font.bold: true
            }
            LabelText {
                text: root.mark + "  " + tr.t(root.health)
                font.bold: true
            }
            Repeater {
                model: ["last", "next", "space"]
                delegate: Item {
                    required property string modelData
                    width: stack.width
                    implicitHeight: value.implicitHeight
                    LabelText {
                        text: tr.t(parent.modelData)
                        opacity: 0.8
                        anchors.left: parent.left
                        anchors.right: value.left
                    }
                    LabelText {
                        id: value
                        anchors.right: parent.right
                        text: parent.modelData === "last" ? root.stamp(root.last) : parent.modelData === "next" ? root.stamp(root.nextSync) : root.freeBytes >= 0 ? Commons.I18n.formatNumber(root.freeBytes / 1073741824, 1) + " GiB" : quota.running ? tr.t("loading") : tr.t("unknown")
                    }
                }
            }
            LabelText {
                visible: !!root.errors
                text: tr.t("errors")
                font.bold: true
            }
            LabelText {
                visible: !!root.errors
                text: root.errors
                width: stack.width
                wrapMode: Text.WrapAnywhere
                maximumLineCount: 5
            }
            Row {
                spacing: Style.space(8)
                Button {
                    text: tr.t("sync")
                    bordered: true
                    enabled: root.online && !!root.last && root.result !== "running"
                    onClicked: root.bar.run("systemctl --user start --no-block omarchy-rclone.service")
                }
                Button {
                    text: tr.t("open")
                    bordered: true
                    onClicked: {
                        root.close();
                        root.bar.run("xdg-open https://drive.google.com/drive/my-drive");
                    }
                }
            }
        }
    }
}
