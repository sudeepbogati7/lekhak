import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import QtQuick
import qs.Commons
import qs.Commons as Commons
import qs.Ui

// Hotkey picker: `lekhak trigger` captures the text, then summons this overlay
// with {id, preview, source}. Picking a template hands the capture id back to
// the CLI, which runs the AI and pastes into the app that had focus.
Item {
  id: root

  property var shell: null
  property var manifest: null

  readonly property string lekhak: Qt.resolvedUrl("bin/lekhak").toString().replace(/^file:\/\//, "")

  property bool opened: false
  property string captureId: ""
  property string previewText: ""
  property string source: ""
  property var templates: []
  property bool previewMode: false
  property string filterText: ""
  property int selectedIndex: 0
  // pick | working | result | error
  property string stage: "pick"
  property string resultText: ""
  property string errorText: ""
  property var activeTemplate: null
  property bool handedOff: false

  readonly property var filtered: {
    var q = root.filterText.toLowerCase()
    var out = []
    for (var i = 0; i < root.templates.length; i++) {
      var t = root.templates[i]
      if (t.enabled === false) continue
      if (!q || String(t.label).toLowerCase().indexOf(q) >= 0 || String(t.trigger).toLowerCase().indexOf(q) >= 0)
        out.push(t)
    }
    return out
  }

  property color background: Commons.Color.menu.background
  property color foreground: Commons.Color.menu.text
  property color border: Commons.Color.menu.border
  property var borderSpec: Border.surfaceSpec("menu", "border", border, Math.max(1, Style.space(2)))
  property color scrim: Commons.Color.menu.scrim
  property color selectedBackground: Commons.Color.menu.selectedBackground
  property color selectedText: Commons.Color.menu.selectedText
  property string fontFamily: Style.font.menuFamily
  readonly property int rowHeight: Math.max(Style.space(34), Style.font.title + Style.spacing.controlPaddingY * 2 + Style.space(6))
  property int cardWidth: Math.min(Style.space(480), panel.width - Style.gapsOut * 2)

  Commons.Translations { id: strings; directory: Qt.resolvedUrl("i18n") }

  function open(payloadJson) {
    var p = {}
    try { p = JSON.parse(payloadJson || "{}") } catch (e) { p = {} }
    // Hotkey pressed again while open: give the earlier capture's clipboard back first.
    if (root.opened && !root.handedOff && root.captureId && root.captureId !== String(p.id || ""))
      Quickshell.execDetached([root.lekhak, "cancel", root.captureId])
    root.captureId = /^[0-9a-f]{16}$/.test(String(p.id || "")) ? String(p.id) : ""
    root.previewText = String(p.preview || "").slice(0, 200)
    root.source = String(p.source || "")
    root.filterText = ""
    root.selectedIndex = 0
    root.stage = "pick"
    root.resultText = ""
    root.errorText = ""
    root.handedOff = false
    root.opened = true
    configProc.running = true
    Qt.callLater(function() { keyCatcher.forceActiveFocus() })
  }

  function close() {
    // Closed from outside (or by us): give the clipboard back unless the CLI owns the capture now.
    if (root.opened && !root.handedOff && root.captureId)
      Quickshell.execDetached([root.lekhak, "cancel", root.captureId])
    root.opened = false
  }

  function dismiss() {
    root.close()
    if (root.shell && typeof root.shell.hide === "function")
      root.shell.hide((root.manifest && root.manifest.id) || "sodeep.lekhak")
  }

  function toggle() {
    if (root.opened) root.dismiss()
    else root.open("{}")
  }

  function handOff(argv) {
    root.handedOff = true
    root.dismiss()
    Quickshell.execDetached(argv)
  }

  function choose(template) {
    if (!template || !root.captureId) return
    root.activeTemplate = template
    if (!root.previewMode) {
      root.handOff([root.lekhak, "apply", root.captureId, String(template.trigger)])
      return
    }
    root.stage = "working"
    applyProc.command = [root.lekhak, "apply", root.captureId, String(template.trigger), "--preview"]
    applyProc.running = true
  }

  // Typed text that matches no template becomes a one-off instruction: "make it sound like a pirate".
  function chooseInstruction(text) {
    var instr = String(text || "").replace(/[()\n]/g, " ").replace(/\s+/g, " ").trim().slice(0, 300)
    if (!instr) return
    root.choose({ trigger: "(" + instr + ")", label: instr })
  }

  function move(delta) {
    var n = root.filtered.length
    if (n === 0) return
    root.selectedIndex = (root.selectedIndex + delta + n) % n
    list.positionViewAtIndex(root.selectedIndex, ListView.Contain)
  }

  Process {
    id: configProc
    running: false
    command: [root.lekhak, "config", "get"]
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        try {
          var cfg = JSON.parse(text)
          root.templates = Array.isArray(cfg.templates) ? cfg.templates.slice(0, 40) : []
          root.previewMode = cfg.preview === true
        } catch (e) {
          console.warn("lekhak: bad config output")
        }
      }
    }
  }

  Process {
    id: applyProc
    running: false
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        var r = {}
        try { r = JSON.parse(text) } catch (e) { r = { ok: false, error: "Lekhak returned nothing" } }
        if (r.ok) {
          root.resultText = String(r.text || "").slice(0, 20000)
          root.stage = "result"
        } else {
          root.errorText = String(r.error || "Something went wrong").slice(0, 400)
          root.stage = "error"
          // The CLI dropped the capture on failure; nothing left to cancel.
          root.handedOff = true
        }
      }
    }
  }

  PointerMoveGate { id: pointerGate; referenceItem: card }

  OverlayWindow {
    id: panel
    shown: root.opened
    WlrLayershell.namespace: "omarchy-lekhak"

    Rectangle { anchors.fill: parent; color: root.scrim }
    MouseArea { anchors.fill: parent; onClicked: root.dismiss() }

    BorderSurface {
      id: card
      width: root.cardWidth
      height: Math.min(content.implicitHeight + card.contentTopInset + card.contentBottomInset, panel.height - Style.gapsOut * 2)
      radius: Style.cornerRadius
      anchors.centerIn: parent
      color: root.background
      borderSpec: root.borderSpec
      padding: Style.spacing.panelPadding

      MouseArea { anchors.fill: parent; onClicked: {} }

      Item {
        id: keyCatcher
        anchors.fill: parent
        focus: true
        Keys.priority: Keys.BeforeItem
        Keys.onPressed: function(event) {
          var k = event.key
          if (k === Qt.Key_Escape) {
            if (root.stage === "pick" && root.filterText) root.filterText = ""
            else root.dismiss()
            event.accepted = true
            return
          }
          if (root.stage === "working") { event.accepted = true; return }
          if (root.stage === "result") {
            if (k === Qt.Key_Return || k === Qt.Key_Enter) root.handOff([root.lekhak, "paste", root.captureId])
            else if (event.text === "c" || event.text === "C") root.handOff([root.lekhak, "copy", root.captureId])
            else if (event.text === "r" || event.text === "R") root.choose(root.activeTemplate)
            event.accepted = true
            return
          }
          if (root.stage === "error") {
            if (k === Qt.Key_Return || k === Qt.Key_Enter) root.dismiss()
            event.accepted = true
            return
          }
          if (Util.editsFilter(event, root.filterText)) {
            root.filterText = Util.editedFilter(event, root.filterText)
            root.selectedIndex = 0
          } else if (k === Qt.Key_Up || (k === Qt.Key_Tab && (event.modifiers & Qt.ShiftModifier)) || k === Qt.Key_Backtab) {
            root.move(-1)
          } else if (k === Qt.Key_Down || k === Qt.Key_Tab) {
            root.move(1)
          } else if (k === Qt.Key_Return || k === Qt.Key_Enter) {
            if (root.filtered.length === 0) root.chooseInstruction(root.filterText)
            else root.choose(root.filtered[root.selectedIndex])
          } else if (!root.filterText && k >= Qt.Key_1 && k <= Qt.Key_9) {
            var i = k - Qt.Key_1
            if (i < root.filtered.length) root.choose(root.filtered[i])
          } else if (event.text && event.text.length === 1 && event.text.charCodeAt(0) > 32 && event.text.charCodeAt(0) !== 127) {
            root.filterText += event.text
            root.selectedIndex = 0
          } else if (event.text === " " && root.filterText) {
            root.filterText += " "
          }
          event.accepted = true
        }
      }

      Column {
        id: content
        anchors.fill: parent
        anchors.topMargin: card.contentTopInset
        anchors.rightMargin: card.contentRightInset
        anchors.bottomMargin: card.contentBottomInset
        anchors.leftMargin: card.contentLeftInset
        spacing: Style.spacing.md

        // Header: glyph + the captured text.
        Row {
          width: parent.width
          spacing: Style.spacing.lg

          Text {
            id: glyph
            textFormat: Text.PlainText
            text: "\u{F0D12}"
            color: root.selectedText
            font.family: root.fontFamily
            font.pixelSize: Style.font.display
            anchors.verticalCenter: parent.verticalCenter
          }

          Column {
            width: parent.width - glyph.width - parent.spacing
            spacing: Style.spacing.xxs
            anchors.verticalCenter: parent.verticalCenter

            Text {
              textFormat: Text.PlainText
              text: root.stage === "pick" ? (root.filterText || strings.t("picker.placeholder"))
                  : root.stage === "working" ? strings.t("picker.working").arg(root.activeTemplate ? root.activeTemplate.label : "")
                  : root.activeTemplate ? root.activeTemplate.label : strings.t("name")
              color: root.foreground
              opacity: root.stage === "pick" && !root.filterText ? 0.58 : 1
              font.family: root.fontFamily
              font.pixelSize: Style.font.heading
              elide: Text.ElideRight
              width: parent.width
            }
            Text {
              textFormat: Text.PlainText
              text: root.previewText.replace(/\s+/g, " ")
              visible: text.length > 0
              color: root.foreground
              opacity: 0.55
              font.family: root.fontFamily
              font.pixelSize: Style.font.body
              elide: Text.ElideRight
              maximumLineCount: 2
              wrapMode: Text.Wrap
              width: parent.width
            }
          }
        }

        Rectangle { width: parent.width; height: Style.spacing.hairline; color: root.foreground; opacity: 0.12 }

        // Template list.
        ListView {
          id: list
          visible: root.stage === "pick"
          width: parent.width
          height: visible ? Math.min(root.filtered.length, 9) * root.rowHeight : 0
          model: root.filtered
          clip: true
          boundsBehavior: Flickable.StopAtBounds
          interactive: root.filtered.length > 9

          delegate: Rectangle {
            required property int index
            required property var modelData
            readonly property bool current: index === root.selectedIndex
            width: list.width
            height: root.rowHeight
            radius: Style.cornerRadius
            color: current ? root.selectedBackground : "transparent"

            Text {
              id: num
              textFormat: Text.PlainText
              text: index < 9 && !root.filterText ? String(index + 1) : ""
              width: Style.space(22)
              horizontalAlignment: Text.AlignHCenter
              anchors.left: parent.left
              anchors.leftMargin: Style.spacing.sm
              anchors.verticalCenter: parent.verticalCenter
              color: root.foreground
              opacity: 0.45
              font.family: root.fontFamily
              font.pixelSize: Style.font.body
            }
            Text {
              textFormat: Text.PlainText
              text: String(modelData.label || "")
              anchors.left: num.right
              anchors.leftMargin: Style.spacing.md
              anchors.right: trig.left
              anchors.rightMargin: Style.spacing.md
              anchors.verticalCenter: parent.verticalCenter
              color: current ? root.selectedText : root.foreground
              font.family: root.fontFamily
              font.pixelSize: Style.font.title
              elide: Text.ElideRight
            }
            Text {
              id: trig
              textFormat: Text.PlainText
              text: "?" + String(modelData.trigger || "")
              anchors.right: parent.right
              anchors.rightMargin: Style.spacing.lg
              anchors.verticalCenter: parent.verticalCenter
              color: root.foreground
              opacity: 0.4
              font.family: root.fontFamily
              font.pixelSize: Style.font.body
            }
            MouseArea {
              id: rowMouse
              anchors.fill: parent
              hoverEnabled: true
              cursorShape: Qt.PointingHandCursor
              onPositionChanged: function(mouse) { if (pointerGate.moved(rowMouse, mouse)) root.selectedIndex = index }
              onClicked: root.choose(modelData)
            }
          }
        }

        Text {
          textFormat: Text.PlainText
          visible: root.stage === "pick" && root.filtered.length === 0 && root.templates.length > 0
          text: strings.t("picker.noMatches").arg(root.filterText)
          color: root.foreground
          opacity: 0.7
          font.family: root.fontFamily
          font.pixelSize: Style.font.title
          width: parent.width
          horizontalAlignment: Text.AlignHCenter
          elide: Text.ElideRight
        }

        // Working spinner.
        Item {
          visible: root.stage === "working"
          width: parent.width
          height: visible ? Style.space(64) : 0
          Text {
            id: spinner
            anchors.centerIn: parent
            textFormat: Text.PlainText
            text: "\u{F0772}"
            color: root.selectedText
            font.family: root.fontFamily
            font.pixelSize: Style.font.display
            RotationAnimation on rotation {
              running: root.stage === "working" && Style.duration(1000) > 0
              from: 0; to: 360; duration: 1000; loops: Animation.Infinite
            }
          }
        }

        // Result preview.
        Flickable {
          id: resultView
          visible: root.stage === "result"
          width: parent.width
          height: visible ? Math.min(resultLabel.implicitHeight, Style.space(320)) : 0
          contentHeight: resultLabel.implicitHeight
          clip: true
          boundsBehavior: Flickable.StopAtBounds
          Text {
            id: resultLabel
            width: resultView.width
            textFormat: Text.PlainText
            text: root.resultText
            wrapMode: Text.Wrap
            color: root.foreground
            font.family: root.fontFamily
            font.pixelSize: Style.font.title
          }
        }

        Text {
          visible: root.stage === "error"
          width: parent.width
          textFormat: Text.PlainText
          text: root.errorText
          wrapMode: Text.Wrap
          color: Commons.Color.urgent
          font.family: root.fontFamily
          font.pixelSize: Style.font.title
        }

        Text {
          width: parent.width
          textFormat: Text.PlainText
          text: root.stage === "result" ? strings.t("picker.resultHint") : strings.t("picker.hint")
          visible: root.stage === "pick" || root.stage === "result"
          color: root.foreground
          opacity: 0.4
          font.family: root.fontFamily
          font.pixelSize: Style.font.caption
          horizontalAlignment: Text.AlignHCenter
        }
      }
    }
  }
}
