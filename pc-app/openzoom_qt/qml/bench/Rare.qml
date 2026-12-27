import QtQuick
import QtQuick.Templates as C

// The places that are needed rarely, the keyboard's first and below a thin line the app's; the list grows out of the word that opens it.
C.Popup {
    id: p
    closePolicy: C.Popup.CloseOnEscape | C.Popup.CloseOnPressOutsideParent
    readonly property int own: nav.sections[4].pages.length          // so many belong to the keyboard
    readonly property var pages: nav.sections[4].pages.concat(nav.sections[5].pages)
    width: 220; height: pages.length * 34 + 13 + 12; padding: 6; focus: true; transformOrigin: C.Popup.TopRight      // (a Popup of the templates has no height of its own)
    enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Ui.d(110) } NumberAnimation { property: "scale"; from: 0.94; to: 1; duration: Ui.quick; easing.type: Ui.easeIn } }
    exit: Transition { NumberAnimation { property: "opacity"; to: 0; duration: Ui.d(90) } NumberAnimation { property: "scale"; to: 0.97; duration: Ui.d(90) } }
    background: Slab {}
    onOpened: { list.currentIndex = -1; list.forceActiveFocus() }
    contentItem: ListView { id: list; implicitHeight: count * 34 + 13; model: p.pages; interactive: false; highlightMoveDuration: Ui.d(80)
        highlight: Item { Rectangle { anchors.fill: parent; anchors.topMargin: list.currentIndex === p.own ? 13 : 0; radius: Ui.r - 2; color: Ui.hover } }
        Keys.onReturnPressed: if (currentIndex >= 0) { nav.go(p.pages[currentIndex].key); p.close() }
        delegate: Item { width: ListView.view.width; height: 34 + gap; readonly property int gap: index === p.own ? 13 : 0; readonly property bool here: nav.page === modelData.key
            Accessible.role: Accessible.MenuItem; Accessible.name: modelData.name
            Rectangle { visible: parent.gap > 0; x: 9; y: 6; width: parent.width - 18; height: 1; color: Ui.hair }
            Lamp { x: 9; anchors.verticalCenter: parent.verticalCenter; anchors.verticalCenterOffset: parent.gap / 2; s: 5.5; visible: parent.here }
            Tx { x: 26; anchors.verticalCenter: parent.verticalCenter; anchors.verticalCenterOffset: parent.gap / 2; text: modelData.name; font.weight: parent.here ? Font.DemiBold : Font.Normal; Accessible.ignored: true }
            MouseArea { anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onEntered: list.currentIndex = index; onClicked: { nav.go(modelData.key); p.close() } } } }
}
