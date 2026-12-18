import QtQuick
import QtQuick.Effects
import QtQuick.Shapes
import Quickshell
import Quickshell.Wayland
import qs.Commons
import qs.Commons as Commons
import qs.Ui

// The floating "Lekhak is working" pill, modelled on Inkwell's: a rainbow ring spins around it and the
// label shimmers while the AI works, then it turns green with a check (text replaced) or orange/red with
// a short message. It never takes keyboard focus and lets clicks through, so typing is never interrupted.
Item {
  id: root

  // hidden | working | done | notice | failed
  property string phase: "hidden"
  property string title: ""
  property string detail: ""
  readonly property bool opened: phase !== "hidden"
  readonly property bool working: phase === "working"

  readonly property var rainbow: ["#a855f7", "#6366f1", "#3b82f6", "#22d3ee", "#f472b6", "#a855f7"]
  readonly property color okColor: "#22c55e"
  readonly property color stateColor: phase === "done" ? okColor
    : phase === "notice" ? Commons.Color.warning
    : phase === "failed" ? Commons.Color.urgent : Commons.Color.accent
  readonly property int ringWidth: Math.max(2, Style.space(2))
  readonly property int radius: Math.max(Style.cornerRadius, Style.space(14))

  function show(payloadJson) {
    var p
    try { p = JSON.parse(payloadJson || "{}") } catch (e) { return }
    var next = String(p.phase || "hidden")
    if (["hidden", "working", "done", "notice", "failed"].indexOf(next) < 0) return
    title = String(p.title || "").slice(0, 120)
    detail = String(p.detail || "").slice(0, 400)
    phase = next
    if (next === "working") hideTimer.interval = 120000          // safety net if the worker dies
    else if (next === "done") hideTimer.interval = 1100
    else hideTimer.interval = Math.min(7000, 3000 + (title.length + detail.length) * 30)
    if (next === "hidden") hideTimer.stop()
    else hideTimer.restart()
  }

  Timer { id: hideTimer; onTriggered: root.phase = "hidden" }

  // Keeps the window up for the 120ms fade-out after the pill hides.
  property bool closing: false
  Timer { id: closeTimer; interval: 160; onTriggered: root.closing = false }

  // Clockwise spin of the ring and glow (constant motion, so linear). Off when animations are off.
  property real spin: 0
  NumberAnimation on spin {
    from: 360; to: 0
    duration: 2400
    loops: Animation.Infinite
    running: root.working && Style.duration(2400) > 0
  }
  // Shimmer sweep across the label: -0.3 → 1.3.
  property real shimmer: 0
  NumberAnimation on shimmer {
    from: -0.3; to: 1.3
    duration: 1800
    loops: Animation.Infinite
    running: root.working && Style.duration(1800) > 0
  }

  OverlayWindow {
    id: win
    shown: root.opened || root.closing
    shownKeyboardFocus: WlrKeyboardFocus.None
    WlrLayershell.namespace: "omarchy-lekhak-hud"
    mask: Region {}

    Item {
      id: pill
      readonly property int padX: Style.space(16)
      readonly property int padY: Style.space(11)
      width: Math.min(Style.space(440), content.implicitWidth + padX * 2 + root.ringWidth * 2)
      height: content.implicitHeight + padY * 2 + root.ringWidth * 2
      anchors.horizontalCenter: parent.horizontalCenter
      anchors.top: parent.top
      anchors.topMargin: Style.space(52) + (root.opened ? 0 : Style.space(8))
      opacity: root.opened ? 1 : 0
      scale: root.opened ? 1 : 0.95
      Behavior on opacity { NumberAnimation { duration: Style.duration(root.opened ? 180 : 120); easing.type: Easing.OutCubic } }
      Behavior on scale { NumberAnimation { duration: Style.duration(180); easing.type: Easing.Bezier; easing.bezierCurve: Style.easeOut } }
      Behavior on anchors.topMargin { NumberAnimation { duration: Style.duration(180); easing.type: Easing.OutCubic } }
      Behavior on width { NumberAnimation { duration: Style.duration(200); easing.type: Easing.OutCubic } }
      Behavior on height { NumberAnimation { duration: Style.duration(200); easing.type: Easing.OutCubic } }

      // Soft rainbow glow behind the pill while working.
      Shape {
        id: glowShape
        anchors.fill: parent
        visible: false
        layer.enabled: true
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
          strokeWidth: 0
          strokeColor: "transparent"
          fillGradient: ConicalGradient {
            centerX: pill.width / 2; centerY: pill.height / 2
            angle: root.spin
            GradientStop { position: 0.0; color: root.rainbow[0] }
            GradientStop { position: 0.2; color: root.rainbow[1] }
            GradientStop { position: 0.4; color: root.rainbow[2] }
            GradientStop { position: 0.6; color: root.rainbow[3] }
            GradientStop { position: 0.8; color: root.rainbow[4] }
            GradientStop { position: 1.0; color: root.rainbow[5] }
          }
          PathRectangle { x: 0; y: 0; width: pill.width; height: pill.height; radius: root.radius }
        }
      }
      MultiEffect {
        source: glowShape
        anchors.fill: glowShape
        anchors.margins: -Style.space(18)
        autoPaddingEnabled: true
        blurEnabled: true
        blur: 1.0
        blurMax: 32
        opacity: root.working ? 0.55 : 0
        Behavior on opacity { NumberAnimation { duration: Style.duration(240); easing.type: Easing.OutCubic } }
      }

      // The ring: a rounded shape filled with the spinning rainbow (or the outcome colour), with the
      // card drawn on top inset by the ring width.
      Shape {
        anchors.fill: parent
        preferredRendererType: Shape.CurveRenderer
        opacity: root.working ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: Style.duration(200) } }
        ShapePath {
          strokeWidth: 0
          strokeColor: "transparent"
          fillGradient: ConicalGradient {
            centerX: pill.width / 2; centerY: pill.height / 2
            angle: root.spin
            GradientStop { position: 0.0; color: root.rainbow[0] }
            GradientStop { position: 0.2; color: root.rainbow[1] }
            GradientStop { position: 0.4; color: root.rainbow[2] }
            GradientStop { position: 0.6; color: root.rainbow[3] }
            GradientStop { position: 0.8; color: root.rainbow[4] }
            GradientStop { position: 1.0; color: root.rainbow[5] }
          }
          PathRectangle { x: 0; y: 0; width: pill.width; height: pill.height; radius: root.radius }
        }
      }
      Rectangle {
        anchors.fill: parent
        radius: root.radius
        color: root.stateColor
        opacity: root.working ? 0 : 1
        Behavior on opacity { NumberAnimation { duration: Style.duration(200) } }
        Behavior on color { ColorAnimation { duration: Style.duration(200) } }
      }
      Rectangle {
        id: card
        anchors.fill: parent
        anchors.margins: root.ringWidth
        radius: Math.max(0, root.radius - root.ringWidth)
        color: Util.alpha(Commons.Color.background, 0.97)
      }

      Row {
        id: content
        x: pill.padX + root.ringWidth
        y: pill.padY + root.ringWidth
        spacing: Style.space(10)

        Text {
          id: icon
          textFormat: Text.PlainText
          anchors.verticalCenter: root.detail === "" ? parent.verticalCenter : undefined
          font.family: Style.font.family
          font.pixelSize: Style.font.title
          text: root.working ? "\u{F0674}" : root.phase === "done" ? "\u{F05E0}"
            : root.phase === "notice" ? "\u{F0026}" : "\u{F0028}"
          color: root.working ? root.rainbow[Math.floor(((360 - root.spin) / 360) * 5) % 5] : root.stateColor
          SequentialAnimation on scale {
            id: bounce
            running: false
            NumberAnimation { to: 1.25; duration: Style.duration(120); easing.type: Easing.OutCubic }
            NumberAnimation { to: 1.0; duration: Style.duration(160); easing.type: Easing.OutCubic }
          }
        }

        Column {
          spacing: Style.space(2)
          width: Math.min(implicitWidth, Style.space(440) - pill.padX * 2 - root.ringWidth * 2 - icon.width - content.spacing)

          Item {
            id: titleBox
            width: titleText.implicitWidth
            height: titleText.implicitHeight
            Text {
              id: titleText
              textFormat: Text.PlainText
              text: root.title + (root.working ? "…" : "")
              font.family: Style.font.family
              font.pixelSize: Style.font.body
              font.bold: true
              color: Commons.Color.popups.text
              elide: Text.ElideRight
              maximumLineCount: 1
              layer.enabled: root.working
            }
            // Shimmer: an accent band sweeping across the letters, painted through the text's shape.
            Rectangle {
              id: sweep
              anchors.fill: titleText
              visible: false
              layer.enabled: true
              gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: Math.max(0, Math.min(1, root.shimmer - 0.15)); color: "transparent" }
                GradientStop { position: Math.max(0, Math.min(1, root.shimmer)); color: root.rainbow[0] }
                GradientStop { position: Math.max(0, Math.min(1, root.shimmer + 0.15)); color: "transparent" }
              }
            }
            MultiEffect {
              anchors.fill: titleText
              visible: root.working
              source: sweep
              maskEnabled: true
              maskSource: titleText
            }
          }

          Text {
            visible: root.detail !== ""
            textFormat: Text.PlainText
            width: Math.min(implicitWidth, Style.space(360))
            text: root.detail
            wrapMode: Text.Wrap
            maximumLineCount: 3
            elide: Text.ElideRight
            font.family: Style.font.family
            font.pixelSize: Style.font.bodySmall
            color: Commons.Color.popups.text
            opacity: 0.7
          }
        }
      }
    }
  }

  onPhaseChanged: {
    if (phase === "done") bounce.restart()
    if (phase === "hidden") { closing = true; closeTimer.restart() }
    else { closing = false; closeTimer.stop() }
  }
}
