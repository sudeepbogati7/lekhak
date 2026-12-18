import QtQuick
import qs.Commons
import qs.Commons as Commons
import qs.Ui

Column {
  id: page
  property var host: null
  readonly property var templates: host && host.cfg.templates ? host.cfg.templates : []
  property int editing: -1
  spacing: Style.spacing.xl

  function save(list) { host.saveTemplates(list) }
  function clone() { return page.templates.map(function(t) { return Object.assign({}, t) }) }
  function updateAt(i, patch) {
    var l = page.clone()
    l[i] = Object.assign(l[i], patch)
    page.save(l)
  }
  function updateFieldFocus() {
    if (host) host.fieldFocused = labelField.activeFocus || triggerField.activeFocus || promptField.activeFocus
  }

  Item {
    width: parent.width
    height: back.implicitHeight
    Button { id: back; iconText: "\u{F0141}"; onClicked: { page.editing = -1; host.page = "dashboard" } }
    PlainLabel {
      anchors.left: back.right; anchors.leftMargin: Style.spacing.md
      anchors.verticalCenter: parent.verticalCenter
      text: host ? host.t("tmpl.title") : ""
      font.pixelSize: Style.font.heading; font.bold: true
    }
    Button {
      anchors.right: parent.right
      bordered: true
      iconText: "\u{F0415}"
      text: host ? host.t("tmpl.add") : ""
      onClicked: {
        var l = page.clone()
        var n = 1
        while (l.some(function(t) { return t.trigger === "custom" + n })) n++
        l.push({ trigger: "custom" + n, label: "Custom " + n, prompt: "Improve the text.", mode: "replace", enabled: true })
        page.save(l)
        page.editing = l.length - 1
      }
    }
  }

  PlainLabel { width: parent.width; wrapMode: Text.Wrap; opacity: 0.6; font.pixelSize: Style.font.bodySmall; text: host ? host.t("tmpl.hint") : "" }

  Repeater {
    model: page.templates
    Rectangle {
      required property var modelData
      required property int index
      width: page.width
      height: rowItem.height + (page.editing === index ? editor.implicitHeight + Style.spacing.lg : 0) + Style.spacing.md * 2
      radius: Style.cornerRadius
      color: page.editing === index ? Util.alpha(Commons.Color.accent, 0.10) : Util.alpha(Commons.Color.foreground, 0.04)

      Item {
        id: rowItem
        x: Style.spacing.lg
        y: Style.spacing.md
        width: parent.width - Style.spacing.lg * 2
        height: Style.space(28)
        ToggleSwitch {
          id: tg
          anchors.left: parent.left
          anchors.verticalCenter: parent.verticalCenter
          checked: modelData.enabled !== false
          onToggled: page.updateAt(index, { enabled: !(modelData.enabled !== false) })
        }
        PlainLabel {
          anchors.left: tg.right; anchors.leftMargin: Style.spacing.lg
          anchors.right: trig.left; anchors.rightMargin: Style.spacing.md
          anchors.verticalCenter: parent.verticalCenter
          text: modelData.label
          font.pixelSize: Style.font.title
        }
        PlainLabel {
          id: trig
          anchors.right: editBtn.left; anchors.rightMargin: Style.spacing.sm
          anchors.verticalCenter: parent.verticalCenter
          text: "?" + modelData.trigger
          opacity: 0.5
          font.family: "monospace"
        }
        Button {
          id: editBtn
          anchors.right: parent.right
          anchors.verticalCenter: parent.verticalCenter
          iconText: page.editing === index ? "\u{F0143}" : "\u{F03EB}"
          onClicked: page.editing = page.editing === index ? -1 : index
        }
      }

      Column {
        id: editor
        visible: page.editing === index
        x: Style.spacing.lg
        anchors.top: rowItem.bottom
        anchors.topMargin: Style.spacing.lg
        width: parent.width - Style.spacing.lg * 2
        spacing: Style.spacing.md

        Row {
          width: parent.width
          spacing: Style.spacing.md
          TextField {
            id: labelField
            width: parent.width * 0.62
            text: modelData.label
            placeholderText: host ? host.t("tmpl.label") : ""
            maximumLength: 40
            onActiveFocusChanged: page.updateFieldFocus()
          }
          TextField {
            id: triggerField
            width: parent.width - labelField.width - parent.spacing
            text: modelData.trigger
            placeholderText: host ? host.t("tmpl.trigger") : ""
            maximumLength: 20
            validator: RegularExpressionValidator { regularExpression: /[a-z0-9-]{1,20}/ }
            onActiveFocusChanged: page.updateFieldFocus()
          }
        }
        TextField {
          id: promptField
          width: parent.width
          text: modelData.prompt
          placeholderText: host ? host.t("tmpl.prompt") : ""
          maximumLength: 600
          onActiveFocusChanged: page.updateFieldFocus()
        }
        Row {
          spacing: Style.spacing.sm
          Button {
            text: host ? host.t("tmpl.modeReplace") : ""
            selected: modelData.mode !== "below"
            bordered: true
            onClicked: page.updateAt(index, { mode: "replace" })
          }
          Button {
            text: host ? host.t("tmpl.modeBelow") : ""
            selected: modelData.mode === "below"
            bordered: true
            onClicked: page.updateAt(index, { mode: "below" })
          }
        }
        Item {
          width: parent.width
          height: doneBtn.implicitHeight
          Button {
            anchors.left: parent.left
            iconText: "\u{F01B4}"
            text: host ? host.t("tmpl.delete") : ""
            onClicked: {
              var l = page.clone()
              l.splice(index, 1)
              page.editing = -1
              page.save(l)
            }
          }
          Button {
            id: doneBtn
            anchors.right: parent.right
            bordered: true
            text: host ? host.t("tmpl.done") : ""
            onClicked: {
              var trig = triggerField.text.trim().toLowerCase()
              var clash = page.templates.some(function(t, i) { return i !== index && t.trigger === trig })
              if (!trig || clash) { triggerField.forceActiveFocus(); return }
              page.updateAt(index, { label: labelField.text.trim() || modelData.label, trigger: trig,
                                     prompt: promptField.text.trim() || modelData.prompt })
              page.editing = -1
              host.fieldFocused = false
            }
          }
        }
      }
    }
  }
}
