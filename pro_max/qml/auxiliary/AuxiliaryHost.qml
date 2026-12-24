import QtQuick
import QtQuick.Window

Item {
    id: host

    required property var api
    required property var skin

    property var ownerWindow: host.Window.window

    width: 0
    height: 0

    PVFeedbackDialog {
        api: host.api
        skin: host.skin

        transientParent: host.ownerWindow
    }

    ProfessionalModeDialog {
        api: host.api
        skin: host.skin

        transientParent: host.ownerWindow
    }

    SimulationConfigDialog {
        api: host.api
        skin: host.skin

        transientParent: host.ownerWindow
    }

    PVMonthMatchDialog {
        api: host.api
        skin: host.skin

        transientParent: host.ownerWindow
    }

    Component.onDestruction: {
        if (host.api)
            host.api.closeActive()
    }
}
