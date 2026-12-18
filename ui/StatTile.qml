import QtQuick
import qs.Commons
import qs.Commons as Commons

Rectangle {
  id: root
  property string icon: ""
  property string label: ""
  property string value: ""
  property string sub: ""
  property real tint: 0.10

  implicitHeight: col.implicitHeight + Style.spacing.xxl * 2
  radius: Style.cornerRadius
  color: Util.alpha(Commons.Color.accent, root.tint)
  border.width: Style.spacing.hairline
  border.color: Util.alpha(Commons.Color.accent, 0.25)

  Column {
    id: col
    anchors.left: parent.left
    anchors.right: parent.right
    anchors.verticalCenter: parent.verticalCenter
    anchors.margins: Style.spacing.xxl
    spacing: Style.spacing.xs

    Row {
      spacing: Style.spacing.md
      PlainLabel { text: root.icon; color: Commons.Color.accent; font.pixelSize: Style.font.body }
      PlainLabel { text: root.label; opacity: 0.75 }
    }
    PlainLabel { text: root.value; font.pixelSize: Style.font.display; font.bold: true; width: parent.width }
    PlainLabel { text: root.sub; visible: text.length > 0; opacity: 0.6; font.pixelSize: Style.font.caption; width: parent.width }
  }
}
