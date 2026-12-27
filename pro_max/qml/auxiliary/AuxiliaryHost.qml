import QtQuick
import QtQuick.Window

Item {
    id: host

    required property var api
    required property var skin

    property var ownerWindow: host.Window.window

    width: 0
    height: 0

    // 光伏返送详情
    PVFeedbackDialog {
        api: host.api
        skin: host.skin

        transientParent: host.ownerWindow
    }

    // 专业分析模式
    ProfessionalModeDialog {
        api: host.api
        skin: host.skin

        transientParent: host.ownerWindow
    }

    // 负荷模拟配置
    SimulationConfigDialog {
        api: host.api
        skin: host.skin

        transientParent: host.ownerWindow
    }

    // 光伏数据月份匹配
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
