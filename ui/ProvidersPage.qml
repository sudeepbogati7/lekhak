import QtQuick
import qs.Commons
import qs.Commons as Commons
import qs.Ui

Column {
  id: page
  property var host: null
  readonly property string focusId: host ? host.providerFocus : ""
  readonly property string activeId: host && host.status ? (host.status.provider || "") : ""
  readonly property var info: {
    var list = host ? host.providers : []
    for (var i = 0; i < list.length; i++) if (list[i].id === page.focusId) return list[i]
    return { id: page.focusId, name: page.focusId, kind: "api", installed: true }
  }
  readonly property var pcfg: host ? host.providerCfg(page.focusId) : ({ models: [], keys: [] })
  readonly property bool isApi: ["gemini", "groq", "openai", "openrouter"].indexOf(page.focusId) >= 0
  readonly property var keyUrls: ({ gemini: "aistudio.google.com/apikey", groq: "console.groq.com/keys",
                                    openai: "platform.openai.com/api-keys", openrouter: "openrouter.ai/keys" })
  readonly property var order: ["claude", "codex", "gemini-cli", "gemini", "groq", "openai", "openrouter"]
  readonly property var names: ({ "claude": "Claude Code", "codex": "Codex", "gemini-cli": "Gemini CLI", "gemini": "Gemini",
                                  "groq": "Groq", "openai": "OpenAI", "openrouter": "OpenRouter" })
  function infoFor(id) {
    var list = host ? host.providers : []
    for (var i = 0; i < list.length; i++) if (list[i].id === id) return list[i]
    return null
  }
  spacing: Style.spacing.xxl

  // ---- Title row.
  Item {
    width: parent.width
    height: back.implicitHeight
    Button { id: back; iconText: "\u{F0141}"; onClicked: host.page = "dashboard" }
    PlainLabel {
      anchors.left: back.right; anchors.leftMargin: Style.spacing.md
      anchors.verticalCenter: parent.verticalCenter
      text: host ? host.t("prov.title") : ""
      font.pixelSize: Style.font.heading; font.bold: true
    }
  }

  // ---- Provider tiles.
  Grid {
    id: tiles
    width: parent.width
    columns: 4
    spacing: Style.spacing.md
    readonly property real tileWidth: (width - spacing * (columns - 1)) / columns
    Repeater {
      model: page.order
      Rectangle {
        required property string modelData
        readonly property var pinfo: page.infoFor(modelData)
        readonly property bool usable: pinfo ? (pinfo.kind === "api" ? pinfo.signedIn : pinfo.installed && pinfo.signedIn !== false) : false
        readonly property bool isFocus: modelData === page.focusId
        width: tiles.tileWidth
        height: tileCol.implicitHeight + Style.spacing.lg * 2
        radius: Style.cornerRadius
        color: isFocus ? Util.alpha(Commons.Color.accent, 0.20) : tileMouse.containsMouse ? Util.alpha(Commons.Color.foreground, 0.08) : Util.alpha(Commons.Color.foreground, 0.04)
        border.width: isFocus ? Style.space(2) : Style.spacing.hairline
        border.color: isFocus ? Commons.Color.accent : Util.alpha(Commons.Color.foreground, 0.1)
        opacity: pinfo && pinfo.kind === "cli" && !pinfo.installed ? 0.45 : 1
        Column {
          id: tileCol
          anchors.centerIn: parent
          width: parent.width - Style.spacing.md * 2
          spacing: Style.spacing.sm
          ProviderLogo { providerId: modelData; anchors.horizontalCenter: parent.horizontalCenter }
          PlainLabel {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            text: page.names[modelData]
            font.pixelSize: Style.font.caption
          }
        }
        // Active badge / ready dot.
        Rectangle {
          visible: modelData === page.activeId || parent.usable
          anchors.top: parent.top; anchors.right: parent.right
          anchors.margins: Style.spacing.sm
          width: Style.space(modelData === page.activeId ? 14 : 7); height: width; radius: width / 2
          color: modelData === page.activeId ? Commons.Color.accent : Util.alpha(Commons.Color.accent, 0.7)
          PlainLabel {
            anchors.centerIn: parent
            visible: modelData === page.activeId
            text: "✓"; font.pixelSize: Style.font.caption; color: Commons.Color.background
          }
        }
        MouseArea {
          id: tileMouse
          anchors.fill: parent
          hoverEnabled: true
          cursorShape: Qt.PointingHandCursor
          onClicked: { host.providerFocus = modelData; host.testResult = "" }
        }
      }
    }
  }

  PlainLabel {
    visible: host && host.detecting && host.providers.length === 0
    text: host ? host.t("prov.detecting") : ""
    opacity: 0.6
  }

  // ---- Status line + use button.
  Item {
    width: parent.width
    height: Math.max(statusCol.implicitHeight, useBtn.implicitHeight)
    Column {
      id: statusCol
      anchors.left: parent.left
      anchors.right: useBtn.left
      anchors.rightMargin: Style.spacing.md
      anchors.verticalCenter: parent.verticalCenter
      spacing: Style.spacing.xxs
      PlainLabel {
        width: parent.width
        font.pixelSize: Style.font.title; font.bold: true
        color: page.focusId === page.activeId ? Commons.Color.accent : Commons.Color.popups.text
        text: !host ? "" : page.focusId === page.activeId ? "\u{F05E0}  " + host.t("prov.active").arg(page.names[page.focusId]) : page.names[page.focusId] || ""
      }
      PlainLabel {
        width: parent.width
        wrapMode: Text.Wrap
        opacity: 0.65
        font.pixelSize: Style.font.bodySmall
        text: {
          if (!host) return ""
          var i = page.info
          if (i.kind === "cli") {
            if (!i.installed) return host.t("prov.notInstalled")
            var bits = []
            if (i.version) bits.push(host.t("prov.version").arg(i.version))
            if (i.signedIn === false) bits.push(host.t("prov.signIn").arg(page.focusId === "gemini-cli" ? "gemini" : page.focusId))
            else if (i.detail) bits.push(i.detail)
            else if (i.signedIn) bits.push(host.t("prov.signedIn"))
            return bits.join(" · ")
          }
          return (i.keys || 0) > 0 ? host.tn("dash.keys", i.keys).arg(i.keys) : host.t("prov.noKeys").arg(page.keyUrls[page.focusId] || "")
        }
      }
    }
    Button {
      id: useBtn
      anchors.right: parent.right
      anchors.verticalCenter: parent.verticalCenter
      visible: page.focusId !== page.activeId
      bordered: true
      text: host ? host.t("prov.use").arg(page.names[page.focusId] || "") : ""
      onClicked: host.useProvider(page.focusId)
    }
  }

  // ---- API keys (API providers only).
  Column {
    visible: page.isApi
    width: parent.width
    spacing: Style.spacing.md
    PanelSectionHeader { text: host ? host.t("prov.apiKeys") : "" }
    Repeater {
      model: page.pcfg.keys || []
      Rectangle {
        required property var modelData
        width: page.width
        height: Style.space(44)
        radius: Style.cornerRadius
        color: Util.alpha(Commons.Color.foreground, 0.05)
        ToggleSwitch {
          id: keyToggle
          anchors.left: parent.left; anchors.leftMargin: Style.spacing.lg
          anchors.verticalCenter: parent.verticalCenter
          checked: modelData.enabled !== false
          onToggled: host.keyAction("toggle", page.focusId, modelData.id)
        }
        Column {
          anchors.left: keyToggle.right; anchors.leftMargin: Style.spacing.lg
          anchors.right: del.left; anchors.rightMargin: Style.spacing.md
          anchors.verticalCenter: parent.verticalCenter
          PlainLabel { width: parent.width; text: modelData.name; font.bold: true }
          PlainLabel { text: "••••" + String(modelData.hint || ""); opacity: 0.55; font.pixelSize: Style.font.caption; font.family: "monospace" }
        }
        Button {
          id: del
          anchors.right: parent.right; anchors.rightMargin: Style.spacing.sm
          anchors.verticalCenter: parent.verticalCenter
          iconText: "\u{F01B4}"
          onClicked: host.keyAction("remove", page.focusId, modelData.id)
        }
      }
    }
    Row {
      width: parent.width
      spacing: Style.spacing.md
      TextField {
        id: keyName
        width: parent.width * 0.3
        placeholderText: host ? host.t("prov.keyName") : ""
        maximumLength: 40
        onActiveFocusChanged: if (host) host.fieldFocused = activeFocus || keyValue.activeFocus
      }
      TextField {
        id: keyValue
        width: parent.width - keyName.width - saveKey.width - parent.spacing * 2
        password: true
        placeholderText: host ? host.t("prov.keyValue") : ""
        maximumLength: 512
        onActiveFocusChanged: if (host) host.fieldFocused = activeFocus || keyName.activeFocus
        onAccepted: saveKey.clicked()
      }
      Button {
        id: saveKey
        iconText: "\u{F0415}"
        bordered: true
        tooltipText: host ? host.t("prov.save") : ""
        onClicked: {
          if (keyValue.text.trim() === "") return
          host.addKey(page.focusId, keyName.text.trim(), keyValue.text.trim())
          keyValue.text = ""; keyName.text = ""
          keyValue.focus = false; keyName.focus = false
          host.fieldFocused = false
        }
      }
    }
    PlainLabel {
      visible: host && host.errorText !== ""
      width: parent.width; wrapMode: Text.Wrap
      color: Commons.Color.urgent
      text: host ? host.errorText : ""
    }
  }

  // ---- Models in fallback order.
  Column {
    width: parent.width
    spacing: Style.spacing.md
    visible: !(page.info.kind === "cli" && !page.info.installed)
    PanelSectionHeader { text: host ? host.t("prov.models") : "" }
    PlainLabel { width: parent.width; wrapMode: Text.Wrap; opacity: 0.6; font.pixelSize: Style.font.bodySmall; text: host ? host.t("prov.modelsHint") : "" }
    Repeater {
      model: page.pcfg.models || []
      Rectangle {
        required property var modelData
        required property int index
        width: page.width
        height: Style.space(36)
        radius: Style.cornerRadius
        color: index === 0 ? Util.alpha(Commons.Color.accent, 0.14) : Util.alpha(Commons.Color.foreground, 0.05)
        Rectangle {
          id: badge
          anchors.left: parent.left; anchors.leftMargin: Style.spacing.lg
          anchors.verticalCenter: parent.verticalCenter
          width: Style.space(20); height: width; radius: width / 2
          color: index === 0 ? Commons.Color.accent : Util.alpha(Commons.Color.foreground, 0.2)
          PlainLabel { anchors.centerIn: parent; text: Commons.I18n.formatNumber(index + 1); font.pixelSize: Style.font.caption; font.bold: true; color: index === 0 ? Commons.Color.background : Commons.Color.popups.text }
        }
        PlainLabel {
          anchors.left: badge.right; anchors.leftMargin: Style.spacing.lg
          anchors.right: modelBtns.left; anchors.rightMargin: Style.spacing.md
          anchors.verticalCenter: parent.verticalCenter
          text: modelData === "" ? "default" : modelData
          font.family: "monospace"
        }
        Row {
          id: modelBtns
          anchors.right: parent.right; anchors.rightMargin: Style.spacing.sm
          anchors.verticalCenter: parent.verticalCenter
          Button {
            visible: index > 0
            iconText: "\u{F0143}"
            onClicked: {
              var m = page.pcfg.models.slice()
              var x = m[index]; m[index] = m[index - 1]; m[index - 1] = x
              host.setModels(page.focusId, m)
            }
          }
          Button {
            visible: page.pcfg.models.length > 1
            iconText: "\u{F0156}"
            onClicked: {
              var m = page.pcfg.models.slice()
              m.splice(index, 1)
              host.setModels(page.focusId, m)
            }
          }
        }
      }
    }
    Row {
      width: parent.width
      spacing: Style.spacing.md
      TextField {
        id: newModel
        width: parent.width - addModel.width - parent.spacing
        placeholderText: host ? host.t("prov.addModel") : ""
        maximumLength: 120
        onActiveFocusChanged: if (host) host.fieldFocused = activeFocus
        onAccepted: addModel.clicked()
      }
      Button {
        id: addModel
        iconText: "\u{F0415}"
        bordered: true
        onClicked: {
          var id = newModel.text.trim()
          if (!id || !/^[A-Za-z0-9._:\/-]+$/.test(id)) return
          var m = (page.pcfg.models || []).filter(function(x) { return x !== "" && x !== id })
          m.push(id)
          host.setModels(page.focusId, m)
          newModel.text = ""
        }
      }
    }
  }

  // ---- Test.
  Item {
    width: parent.width
    height: Math.max(testBtn.implicitHeight, testLabel.implicitHeight)
    Button {
      id: testBtn
      anchors.left: parent.left
      bordered: true
      iconText: "\u{F040A}"
      iconSpinning: host ? host.testing : false
      text: host ? (host.testing ? host.t("prov.testing") : host.t("prov.test")) : ""
      onClicked: if (!host.testing) host.runTest(page.focusId)
    }
    PlainLabel {
      id: testLabel
      anchors.left: testBtn.right; anchors.leftMargin: Style.spacing.lg
      anchors.right: parent.right
      anchors.verticalCenter: parent.verticalCenter
      wrapMode: Text.Wrap
      maximumLineCount: 3
      font.pixelSize: Style.font.bodySmall
      opacity: 0.8
      text: host ? host.testResult : ""
    }
  }
}
