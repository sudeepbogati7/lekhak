import QtQuick
import qs.Commons
import qs.Commons as Commons

// Every label in Lekhak is plain text: model output and history are untrusted.
Text {
  textFormat: Text.PlainText
  color: Commons.Color.popups.text
  font.family: Style.font.family
  font.pixelSize: Style.font.body
  elide: Text.ElideRight
}
