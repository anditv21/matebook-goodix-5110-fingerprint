/* Fingerprint feedback for the KDE Plasma lock screen.
 * Part of https://github.com/anditv21/matebook-goodix-5110-fingerprint
 * Installed into the Plasma shell package by apply-lockscreen.sh. */
import QtQuick
import QtQuick.Layouts
import org.kde.plasma.components as PlasmaComponents3
import org.kde.kirigami as Kirigami
import org.kde.kscreenlocker as ScreenLocker

ColumnLayout {
    id: fp
    Layout.alignment: Qt.AlignHCenter
    Layout.fillWidth: true
    Layout.topMargin: Kirigami.Units.gridUnit
    spacing: Kirigami.Units.smallSpacing

    readonly property int fpKind: ScreenLocker.Authenticator.Fingerprint
    property bool seen: false
    property string mode: "ready"          // ready | error | paused
    readonly property bool de: Qt.locale().name.startsWith("de")
    visible: seen || (authenticator.authenticatorTypes & fpKind)

    function flash(newMode) {
        mode = newMode;
        shake.restart();
        back.restart();
    }

    Connections {
        target: authenticator
        function onNoninteractiveInfo(kind, auth) {
            if (kind & fp.fpKind) { fp.seen = true; if (fp.mode !== "error") fp.mode = "ready"; }
        }
        function onNoninteractiveError(kind, auth) {
            if (kind & fp.fpKind) { fp.seen = true; fp.flash("error"); }
        }
        function onFailed(kind) {
            if (kind & fp.fpKind) { fp.seen = true; fp.flash("paused"); }
        }
    }

    Timer { id: back; interval: 2500; onTriggered: fp.mode = "ready" }

    Item {
        Layout.alignment: Qt.AlignHCenter
        implicitWidth: Kirigami.Units.iconSizes.huge * 1.4
        implicitHeight: Kirigami.Units.iconSizes.huge * 1.4

        Rectangle {               // soft halo
            anchors.centerIn: parent
            width: parent.width; height: width; radius: width / 2
            color: fp.mode === "error" ? Kirigami.Theme.negativeTextColor : Kirigami.Theme.highlightColor
            opacity: 0.35
            SequentialAnimation on opacity {
                running: fp.mode === "ready" && fp.visible
                loops: Animation.Infinite
                NumberAnimation { from: 0.05; to: 0.30; duration: 1100; easing.type: Easing.InOutSine }
                NumberAnimation { from: 0.30; to: 0.05; duration: 1100; easing.type: Easing.InOutSine }
            }
        }
        Kirigami.Icon {
            id: icon
            anchors.centerIn: parent
            width: Kirigami.Units.iconSizes.huge; height: width
            source: "fingerprint-symbolic"
            isMask: true
            color: fp.mode === "error" ? Kirigami.Theme.negativeTextColor
                 : fp.mode === "paused" ? Kirigami.Theme.disabledTextColor
                 : Kirigami.Theme.textColor
            transform: Translate { id: tx }
        }
        SequentialAnimation {
            id: shake
            NumberAnimation { target: tx; property: "x"; to: -14; duration: 60 }
            NumberAnimation { target: tx; property: "x"; to: 14; duration: 90 }
            NumberAnimation { target: tx; property: "x"; to: -9; duration: 80 }
            NumberAnimation { target: tx; property: "x"; to: 6; duration: 70 }
            NumberAnimation { target: tx; property: "x"; to: 0; duration: 60 }
        }
    }

    PlasmaComponents3.Label {
        Layout.fillWidth: true
        horizontalAlignment: Text.AlignHCenter
        textFormat: Text.PlainText
        color: fp.mode === "error" ? Kirigami.Theme.negativeTextColor : Kirigami.Theme.textColor
        text: fp.mode === "error"
              ? (fp.de ? "Nicht erkannt – nochmal auflegen" : "Not recognised – try again")
            : fp.mode === "paused"
              ? (fp.de ? "Kurz warten – oder Passwort eingeben" : "Wait a moment – or enter your password")
            : (fp.de ? "Finger auf den Fingerabdrucksensor legen" : "Place your finger on the fingerprint sensor")
    }
}
