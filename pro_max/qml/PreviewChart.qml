import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../qml_kit"

Rectangle {
    id: root

    required property var ui
    required property var dialogs

    readonly property var b: ui.b
    readonly property var v: ui.v

    property real zoomLevel: 1.0

    readonly property real minimumZoom: 0.1
    readonly property real maximumZoom: 10.0

    property int zoomRevision: 0

    property bool detailsExpanded: true
    property int detailsTab: 1

    readonly property bool menuOpen: chartMenu.visible

    readonly property bool narrowLayout: ui.narrowLayout

    readonly property bool compactToolbar: width < 680

    readonly property bool singleMode: !ui.gridMode

    readonly property string liveImageUrl:
        String(b.imageUrl || "")

    readonly property string message:
        String(b.chartMessage || "")

    readonly property bool renderingMessage:
        message.indexOf("正在") === 0

    readonly property bool renderFailed:
        message.indexOf("渲染错误") === 0

    // 请求地址与桥接层的瞬时空地址分离。
    // 在后台切换分组、重采样或重新渲染时保留上一张图。
    property string requestedImageUrl: ""

    readonly property bool imageLoading:
        chartImage.status === Image.Loading

    readonly property bool imageLoadFailed:
        chartImage.status === Image.Error
        && requestedImageUrl.length > 0
        && liveImageUrl.length > 0

    readonly property bool updating:
        singleMode
        && !renderFailed
        && (
            b.busy
            || renderingMessage
            || imageLoading
        )

    readonly property bool hasDisplayImage:
        requestedImageUrl.length > 0
        && !imageLoadFailed
        && !renderFailed
        && (
            liveImageUrl.length > 0
            || updating
        )

    readonly property bool currentImageReady:
        singleMode
        && liveImageUrl.length > 0
        && liveImageUrl === requestedImageUrl
        && chartImage.status === Image.Ready
        && !b.busy
        && !renderingMessage
        && !renderFailed

    readonly property bool canZoom:
        singleMode && hasDisplayImage

    readonly property bool showInitialState:
        singleMode
        && (
            !hasDisplayImage
            || (
                imageLoading
                && !hasCompletedImage
            )
        )

    property bool hasCompletedImage: false

    readonly property int dateCount: dateList.count

    readonly property int detailHeight:
        Math.max(
            96,
            Math.min(144, Math.round(height * 0.18))
        )

    readonly property int displayedDetailsHeight:
        ui.compact
        ? 0
        : detailsExpanded
          ? detailHeight
          : 36

    readonly property string zoomText:
        Math.round(zoomLevel * 100) + "%"

    color: theme.surface
    radius: theme.radiusPanel

    border.color: theme.borderSubtle

    clip: true

    // 独立工具按钮，避免 Basic 默认 highlighted 颜色不明确。
    component ChartButton: Button {
        id: control

        property bool selected: false
        property string tip: ""

        hoverEnabled: true

        implicitHeight: 30

        implicitWidth: Math.max(
            30,
            contentItem.implicitWidth + leftPadding + rightPadding
        )

        leftPadding: 9
        rightPadding: 9
        topPadding: 0
        bottomPadding: 0

        font.pixelSize: theme.fControl
        font.bold: selected

        Accessible.name: text

        background: Rectangle {
            radius: theme.radiusCtl

            color: {
                if (!control.enabled)
                    return theme.transparent

                if (control.down)
                    return theme.surfacePressed

                if (control.selected)
                    return control.hovered
                           ? theme.selectionHover
                           : theme.selection

                return control.hovered
                       ? theme.surfaceHover
                       : theme.transparent
            }

            border.width: control.visualFocus ? 2 : 1

            border.color: control.visualFocus
                          ? theme.focus
                          : control.selected
                            ? theme.accent
                            : theme.transparent
        }

        contentItem: Text {
            text: control.text
            font: control.font

            color: !control.enabled
                   ? theme.textDisabled
                   : control.selected
                     ? theme.accent
                     : theme.textPrimary

            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter

            textFormat: Text.PlainText
            elide: Text.ElideRight
        }

        ToolTip.visible: hovered && tip.length > 0
        ToolTip.delay: 500
        ToolTip.text: tip
    }

    component ChartDivider: Rectangle {
        implicitWidth: 1
        implicitHeight: 20

        color: theme.borderSubtle
    }

    component DetailTab: Button {
        id: control

        property bool selected: false

        hoverEnabled: true

        implicitHeight: 34
        implicitWidth: contentItem.implicitWidth + 20

        leftPadding: 10
        rightPadding: 10
        topPadding: 0
        bottomPadding: 0

        font.pixelSize: theme.fControl
        font.bold: selected

        background: Rectangle {
            radius: theme.radiusCtl

            color: control.down
                   ? theme.surfacePressed
                   : control.hovered
                     ? theme.surfaceHover
                     : theme.transparent

            border.width: control.visualFocus ? 2 : 0
            border.color: theme.focus

            Rectangle {
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.bottom: parent.bottom

                width: parent.width - 20
                height: 2

                radius: 1

                visible: control.selected

                color: theme.accent
            }
        }

        contentItem: Text {
            text: control.text
            font: control.font

            color: control.selected
                   ? theme.accent
                   : theme.textSecondary

            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter

            textFormat: Text.PlainText
        }
    }

    function fit() {
        ++zoomRevision

        viewport.cancelFlick()

        zoomLevel = 1.0

        viewport.contentX = 0
        viewport.contentY = 0
    }

    function zoom(factor) {
        if (!Number.isFinite(factor) || factor <= 0)
            return

        const next = Math.max(
            minimumZoom,
            Math.min(maximumZoom, zoomLevel * factor)
        )

        if (Math.abs(next - zoomLevel) < 0.000001)
            return

        viewport.cancelFlick()

        // 使用图像坐标而不是整个 Flickable 的坐标保存视觉中心，
        // 避免图像从居中适应切换为可滚动状态时发生偏移。
        const oldWidth = Math.max(1, chartImage.width)
        const oldHeight = Math.max(1, chartImage.height)

        const centerX = viewport.contentX + viewport.width / 2
        const centerY = viewport.contentY + viewport.height / 2

        const rx = (centerX - chartImage.x) / oldWidth
        const ry = (centerY - chartImage.y) / oldHeight

        const revision = ++zoomRevision

        zoomLevel = next

        Qt.callLater(function() {
            if (revision !== root.zoomRevision)
                return

            const targetX = chartImage.x
                            + rx * chartImage.width
                            - viewport.width / 2

            const targetY = chartImage.y
                            + ry * chartImage.height
                            - viewport.height / 2

            viewport.contentX = Math.max(
                0,
                Math.min(
                    Math.max(0, viewport.contentWidth - viewport.width),
                    targetX
                )
            )

            viewport.contentY = Math.max(
                0,
                Math.min(
                    Math.max(0, viewport.contentHeight - viewport.height),
                    targetY
                )
            )
        })
    }

    function resetSession() {
        dismissMenus()

        detailsExpanded = !ui.narrowLayout
        detailsTab = 1

        hasCompletedImage = false

        requestedImageUrl = ""

        fit()

        if (liveImageUrl.length > 0)
            requestedImageUrl = liveImageUrl

        dateList.positionViewAtBeginning()
        grid.positionViewAtBeginning()
    }

    function clearSession() {
        dismissMenus()

        ++zoomRevision

        viewport.cancelFlick()

        requestedImageUrl = ""
        hasCompletedImage = false

        zoomLevel = 1.0

        viewport.contentX = 0
        viewport.contentY = 0
    }

    function dismissMenus() {
        chartMenu.close()
    }

    function syncImage() {
        if (!ui.visible || !b.active)
            return

        if (liveImageUrl.length > 0) {
            if (requestedImageUrl !== liveImageUrl)
                requestedImageUrl = liveImageUrl

            return
        }

        // 异步更新期间不清除已完成的图像。
        if (b.busy || renderingMessage)
            return

        // 等待同一轮桥接属性更新完成，避免瞬时空地址引起闪白。
        Qt.callLater(function() {
            if (!root.ui.visible || !root.b.active)
                return

            if (root.liveImageUrl.length === 0
                    && !root.b.busy
                    && !root.renderingMessage) {
                root.requestedImageUrl = ""
                root.hasCompletedImage = false
            }
        })
    }

    function retryImage() {
        if (!b.active || b.busy)
            return

        if (imageLoadFailed) {
            requestedImageUrl = ""
            hasCompletedImage = false
        }

        b.retryCurrent()

        Qt.callLater(root.syncImage)
    }

    function showDetails(index) {
        if (detailsExpanded && detailsTab === index) {
            detailsExpanded = false
            return
        }

        detailsTab = index
        detailsExpanded = true
    }

    function moveByWheel(delta) {
        if (!b.active || b.busy || delta === 0)
            return

        if (delta > 0) {
            if (ui.canMovePrevious)
                b.move(-1)
        } else {
            if (ui.canMoveNext)
                b.move(1)
        }
    }

    onLiveImageUrlChanged: syncImage()

    onMessageChanged: syncImage()

    onNarrowLayoutChanged: {
        detailsExpanded = !narrowLayout
    }

    Component.onCompleted: {
        detailsExpanded = !narrowLayout
        syncImage()
    }

    Connections {
        target: root.b

        function onBusyChanged() {
            root.syncImage()
        }
    }

    Connections {
        target: root.ui

        function onVisibleChanged() {
            if (root.ui.visible)
                root.syncImage()
        }

        function onCurrentGroupChanged() {
            dateList.positionViewAtBeginning()
        }

        function onGridModeChanged() {
            chartMenu.close()

            if (root.ui.gridMode)
                grid.positionViewAtBeginning()
            else
                root.syncImage()
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 1

        spacing: 0

        // ========================================================
        // 图表工具条：固定 40 px，不使用 Flow 换行
        // ========================================================

        Item {
            id: chartToolbar

            Layout.fillWidth: true
            Layout.preferredHeight: 40
            Layout.minimumHeight: 40
            Layout.maximumHeight: 40

            clip: true

            RowLayout {
                anchors.fill: parent

                anchors.leftMargin: 6
                anchors.rightMargin: 6

                spacing: root.compactToolbar ? 2 : 4

                ChartButton {
                    visible: !root.ui.compact

                    text: "数据"

                    selected: root.ui.navigationVisible

                    tip: selected
                         ? "收起数据导航"
                         : "打开数据分组导航"

                    onClicked: root.ui.toggleNavigation()
                }

                ChartButton {
                    visible: !root.ui.compact

                    text: "设置"

                    selected: root.ui.settingsVisible

                    tip: selected
                         ? "收起预览设置"
                         : "打开预览设置"

                    onClicked: root.ui.toggleSettings()
                }

                ChartDivider {
                    visible: !root.ui.compact

                    Layout.leftMargin: 2
                    Layout.rightMargin: 2
                }

                // <900：分组切换移入图表工具条，避免顶部拥挤。
                ChartButton {
                    visible: root.narrowLayout

                    text: "上一组"

                    enabled: root.ui.canMovePrevious

                    tip: "上一组（左方向键）"

                    onClicked: root.b.move(-1)
                }

                ChartButton {
                    visible: root.narrowLayout

                    text: "下一组"

                    enabled: root.ui.canMoveNext

                    tip: "下一组（右方向键）"

                    onClicked: root.b.move(1)
                }

                ChartDivider {
                    visible: root.narrowLayout

                    Layout.leftMargin: 2
                    Layout.rightMargin: 2
                }

                ChartButton {
                    text: "适应窗口"

                    enabled: root.singleMode

                    tip: "恢复适应窗口的图表尺寸"

                    onClicked: root.fit()
                }

                ChartButton {
                    Layout.preferredWidth: 30

                    leftPadding: 0
                    rightPadding: 0

                    text: "−"

                    font.pixelSize: theme.fSectionTitle

                    enabled: root.canZoom
                             && root.zoomLevel > root.minimumZoom

                    tip: "缩小（Ctrl + 滚轮）"

                    Accessible.name: "缩小"

                    onClicked: root.zoom(1 / 1.2)
                }

                ChartButton {
                    Layout.preferredWidth: 52

                    leftPadding: 0
                    rightPadding: 0

                    text: root.zoomText

                    font.pixelSize: theme.fCaption

                    enabled: root.singleMode

                    tip: "重置缩放比例"

                    Accessible.name: "重置缩放比例"

                    onClicked: root.fit()
                }

                ChartButton {
                    Layout.preferredWidth: 30

                    leftPadding: 0
                    rightPadding: 0

                    text: "+"

                    font.pixelSize: theme.fSectionTitle

                    enabled: root.canZoom
                             && root.zoomLevel < root.maximumZoom

                    tip: "放大（Ctrl + 滚轮）"

                    Accessible.name: "放大"

                    onClicked: root.zoom(1.2)
                }

                ChartDivider {
                    Layout.leftMargin: 2
                    Layout.rightMargin: 2
                }

                ChartButton {
                    text: root.ui.gridMode
                          ? "单张视图"
                          : "网格视图"

                    selected: root.ui.gridMode

                    enabled: root.b.active

                    tip: root.ui.gridMode
                         ? "返回当前分组的单张预览"
                         : "以网格浏览多个分组"

                    onClicked:
                        root.ui.switchGrid(!root.ui.gridMode)
                }

                // 当前文件只具备静态 Image 预览实现。
                // 保留入口及原有文案，不提供没有处理逻辑的可点击按钮。
                Item {
                    Layout.preferredWidth:
                        interactionButton.implicitWidth

                    Layout.preferredHeight: 30

                    ChartButton {
                        id: interactionButton

                        anchors.fill: parent

                        text: "交互模式"

                        enabled: false
                    }

                    HoverHandler {
                        id: interactionHover
                    }

                    ToolTip.visible: interactionHover.hovered
                    ToolTip.delay: 400

                    ToolTip.text:
                        root.b.capabilities.plotly
                        ? "当前预览使用静态图表，暂不支持交互模式。"
                        : "当前环境不支持交互模式，可使用缩放和拖动查看图表。"
                }

                Item {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                }

                ChartButton {
                    id: exportButton

                    text: "导出"

                    enabled: root.currentImageReady

                    tip: "复制图像或导出图表及数据"

                    onClicked: {
                        chartMenu.popup(
                            exportButton,
                            exportButton.width - chartMenu.width,
                            exportButton.height + 4
                        )
                    }
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 1

            color: theme.borderSubtle
        }

        // ========================================================
        // 主画布
        // ========================================================

        Rectangle {
            id: canvas

            Layout.fillWidth: true
            Layout.fillHeight: true

            Layout.minimumWidth: 0
            Layout.minimumHeight: 100

            color: theme.surfaceSubtle

            clip: true

            // ----------------------------------------------------
            // 单张预览
            // ----------------------------------------------------

            Flickable {
                id: viewport

                anchors.fill: parent
                anchors.margins: 4

                visible: root.singleMode

                clip: true

                boundsBehavior: Flickable.StopAtBounds

                flickableDirection: Flickable.AutoFlickDirection

                contentWidth: Math.max(
                    width,
                    chartImage.width
                )

                contentHeight: Math.max(
                    height,
                    chartImage.height
                )

                ScrollBar.vertical: ScrollBar {
                    policy: ScrollBar.AsNeeded
                }

                ScrollBar.horizontal: ScrollBar {
                    policy: ScrollBar.AsNeeded
                }

                Image {
                    id: chartImage

                    readonly property real originalWidth:
                        Math.max(1, sourceSize.width)

                    readonly property real originalHeight:
                        Math.max(1, sourceSize.height)

                    readonly property real fitScale:
                        Math.max(
                            0,
                            Math.min(
                                viewport.width / originalWidth,
                                viewport.height / originalHeight
                            )
                        )

                    source: root.requestedImageUrl

                    visible: root.hasDisplayImage

                    cache: false

                    asynchronous: true

                    // Qt 6.11：切换异步图片时保留既有纹理，
                    // 避免连续切组、拟合或重采样导致画布闪白。
                    retainWhileLoading: true

                    smooth: true
                    mipmap: true

                    fillMode: Image.PreserveAspectFit

                    width: originalWidth
                           * fitScale
                           * root.zoomLevel

                    height: originalHeight
                            * fitScale
                            * root.zoomLevel

                    x: Math.max(
                        0,
                        (viewport.width - width) / 2
                    )

                    y: Math.max(
                        0,
                        (viewport.height - height) / 2
                    )

                    onStatusChanged: {
                        if (status === Image.Ready) {
                            root.hasCompletedImage = true
                            root.fit()
                        }
                    }
                }

                // 普通滚轮：切换分组。
                WheelHandler {
                    target: null

                    acceptedModifiers: Qt.NoModifier

                    onWheel: function(event) {
                        if (event.angleDelta.y === 0)
                            return

                        root.moveByWheel(event.angleDelta.y)

                        event.accepted = true
                    }
                }

                // Ctrl + 滚轮：围绕当前视觉中心缩放。
                WheelHandler {
                    target: null

                    acceptedModifiers: Qt.ControlModifier

                    onWheel: function(event) {
                        if (event.angleDelta.y === 0)
                            return

                        if (root.canZoom) {
                            root.zoom(
                                event.angleDelta.y > 0
                                ? 1.1
                                : 1 / 1.1
                            )
                        }

                        event.accepted = true
                    }
                }

                TapHandler {
                    acceptedButtons: Qt.RightButton

                    onTapped: function(point, button) {
                        if (root.currentImageReady)
                            chartMenu.popup()
                    }
                }
            }

            // ----------------------------------------------------
            // 初始加载、空状态及错误恢复
            // ----------------------------------------------------

            ColumnLayout {
                id: initialState

                anchors.centerIn: parent

                width: Math.max(
                    0,
                    Math.min(440, parent.width - 40)
                )

                spacing: 10

                visible: root.showInitialState

                BusyIndicator {
                    Layout.alignment: Qt.AlignHCenter
                    Layout.preferredWidth: 32
                    Layout.preferredHeight: 32

                    running: initialState.visible
                             && root.updating
                             && !root.imageLoadFailed

                    visible: running
                }

                Label {
                    Layout.fillWidth: true

                    text: {
                        if (root.renderFailed)
                            return root.message

                        if (root.imageLoadFailed)
                            return "图表加载失败，请重新加载。"

                        if (root.message.length > 0)
                            return root.message

                        if (root.updating)
                            return "正在加载图表…"

                        if (root.ui.groupCount === 0)
                            return "暂无可预览的数据"

                        return "当前分组暂无预览图表"
                    }

                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter

                    color: root.renderFailed || root.imageLoadFailed
                           ? theme.danger
                           : theme.textSecondary

                    wrapMode: Text.Wrap
                    textFormat: Text.PlainText

                    font.pixelSize: theme.fBodyStrong
                }

                Button {
                    id: retryButton

                    Layout.alignment: Qt.AlignHCenter
                    Layout.preferredHeight: theme.controlHeight

                    visible: root.renderFailed || root.imageLoadFailed

                    text: "重新加载"

                    enabled: root.b.active && !root.b.busy

                    hoverEnabled: true

                    leftPadding: 16
                    rightPadding: 16

                    background: Rectangle {
                        radius: theme.radiusCtl

                        color: retryButton.down
                               ? theme.surfacePressed
                               : retryButton.hovered
                                 ? theme.surfaceHover
                                 : theme.surfaceRaised

                        border.color: retryButton.visualFocus
                                      ? theme.focus
                                      : theme.border
                    }

                    contentItem: Text {
                        text: retryButton.text

                        color: retryButton.enabled
                               ? theme.textPrimary
                               : theme.textDisabled

                        font.pixelSize: theme.fControl

                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }

                    onClicked: root.retryImage()
                }
            }

            // ----------------------------------------------------
            // 后台更新：保留原图，只显示轻量状态提示
            // ----------------------------------------------------

            Rectangle {
                id: updateBadge

                anchors.top: parent.top
                anchors.right: parent.right

                anchors.topMargin: 12
                anchors.rightMargin: 12

                visible: root.singleMode
                         && root.updating
                         && root.hasCompletedImage
                         && root.hasDisplayImage
                         && !root.showInitialState

                width: Math.min(
                    Math.max(0, parent.width - 24),
                    Math.max(
                        136,
                        Math.min(
                            360,
                            updateLabel.implicitWidth + 50
                        )
                    )
                )

                height: 34

                radius: theme.radiusMenu

                color: theme.surfaceRaised

                border.color: theme.border

                RowLayout {
                    anchors.fill: parent

                    anchors.leftMargin: 9
                    anchors.rightMargin: 12

                    spacing: 7

                    BusyIndicator {
                        Layout.preferredWidth: 18
                        Layout.preferredHeight: 18

                        running: updateBadge.visible
                    }

                    Label {
                        id: updateLabel

                        Layout.fillWidth: true
                        Layout.minimumWidth: 0

                        text: root.renderingMessage
                              ? root.message
                              : "正在更新图表…"

                        color: theme.textSecondary

                        font.pixelSize: theme.fCaption

                        elide: Text.ElideRight
                        textFormat: Text.PlainText

                        HoverHandler {
                            id: updateHover
                        }

                        ToolTip.visible:
                            updateHover.hovered && truncated

                        ToolTip.text: text
                    }
                }
            }

            // ----------------------------------------------------
            // 网格预览
            // ----------------------------------------------------

            ColumnLayout {
                id: gridContainer

                anchors.fill: parent
                anchors.margins: 8

                visible: root.ui.gridMode

                spacing: 6

                Item {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    Layout.minimumWidth: 0
                    Layout.minimumHeight: 0

                    GridView {
                        id: grid

                        anchors.fill: parent

                        readonly property int columns:
                            width >= 1120 ? 4
                            : width >= 720 ? 3
                            : width >= 420 ? 2
                            : 1

                        clip: true

                        boundsBehavior: Flickable.StopAtBounds

                        cellWidth:
                            Math.max(
                                1,
                                Math.floor(
                                    Math.max(1, width - 10)
                                    / columns
                                )
                            )

                        cellHeight: Math.max(
                            156,
                            Math.min(250, cellWidth * 0.72)
                        )

                        model: root.ui.gridMode
                               ? root.b.gridRows
                               : []

                        ScrollBar.vertical: ScrollBar {
                            policy: ScrollBar.AsNeeded
                        }

                        delegate: Item {
                            id: tile

                            required property var modelData

                            readonly property int groupIndex:
                                Number(modelData.groupIndex)

                            readonly property bool current:
                                groupIndex === root.ui.currentGroup

                            readonly property string imageAddress:
                                String(modelData.url || "")

                            readonly property string titleText: {
                                const asset = String(
                                    modelData.asset || ""
                                )

                                const month = String(
                                    modelData.month || ""
                                )

                                let title = String(groupIndex + 1)

                                if (asset)
                                    title += " · " + asset

                                if (month)
                                    title += " · " + month

                                return title
                            }

                            width: grid.cellWidth
                            height: grid.cellHeight

                            Rectangle {
                                id: tileCard

                                anchors.fill: parent
                                anchors.margins: 4

                                color: tileHover.hovered
                                       ? theme.surfaceHover
                                       : theme.surface

                                radius: theme.radiusPanel

                                border.width: tile.current ? 2 : 1

                                border.color: tile.current
                                              ? theme.accent
                                              : tileHover.hovered
                                                ? theme.borderStrong
                                                : theme.borderSubtle

                                clip: true

                                ColumnLayout {
                                    anchors.fill: parent
                                    anchors.margins: 7

                                    spacing: 5

                                    Item {
                                        Layout.fillWidth: true
                                        Layout.fillHeight: true

                                        Layout.minimumWidth: 0
                                        Layout.minimumHeight: 0

                                        Image {
                                            id: tileImage

                                            anchors.fill: parent

                                            source: tile.imageAddress

                                            cache: false
                                            asynchronous: true

                                            retainWhileLoading: true

                                            smooth: true

                                            fillMode:
                                                Image.PreserveAspectFit
                                        }

                                        BusyIndicator {
                                            anchors.centerIn: parent

                                            width: 24
                                            height: 24

                                            running:
                                                gridContainer.visible
                                                && tileImage.status
                                                   === Image.Loading

                                            visible: running
                                        }

                                        Label {
                                            anchors.centerIn: parent

                                            width: Math.max(
                                                0,
                                                parent.width - 16
                                            )

                                            visible:
                                                !tile.imageAddress
                                                || tileImage.status
                                                   === Image.Error

                                            text: tileImage.status
                                                  === Image.Error
                                                  ? "图表加载失败"
                                                  : String(
                                                        tile.modelData.status
                                                        || "暂无预览"
                                                    )

                                            color: tileImage.status
                                                   === Image.Error
                                                   ? theme.danger
                                                   : theme.textSecondary

                                            font.pixelSize: theme.fCaption

                                            horizontalAlignment:
                                                Text.AlignHCenter

                                            wrapMode: Text.Wrap
                                            textFormat: Text.PlainText
                                        }
                                    }

                                    Rectangle {
                                        Layout.fillWidth: true
                                        Layout.preferredHeight: 1

                                        color: theme.borderSubtle
                                    }

                                    Label {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0
                                        Layout.preferredHeight: 23

                                        text: tile.titleText

                                        horizontalAlignment:
                                            Text.AlignHCenter

                                        verticalAlignment:
                                            Text.AlignVCenter

                                        color: tile.current
                                               ? theme.accent
                                               : theme.textPrimary

                                        font.pixelSize: theme.fCaption
                                        font.bold: tile.current

                                        textFormat: Text.PlainText

                                        elide: Text.ElideMiddle
                                    }
                                }

                                HoverHandler {
                                    id: tileHover

                                    cursorShape: root.b.busy
                                                 ? Qt.ArrowCursor
                                                 : Qt.PointingHandCursor
                                }

                                TapHandler {
                                    enabled: root.b.active
                                             && !root.b.busy

                                    acceptedButtons: Qt.LeftButton

                                    onTapped: {
                                        root.ui.switchGrid(false)
                                        root.b.navigate(tile.groupIndex)
                                    }
                                }

                                ToolTip.visible: tileHover.hovered
                                ToolTip.delay: 650

                                ToolTip.text: tile.titleText
                            }
                        }
                    }

                    ColumnLayout {
                        anchors.centerIn: parent

                        visible: root.ui.gridMode && grid.count === 0

                        spacing: 8

                        BusyIndicator {
                            Layout.alignment: Qt.AlignHCenter
                            Layout.preferredWidth: 30
                            Layout.preferredHeight: 30

                            running: root.ui.gridMode
                                     && grid.count === 0
                                     && root.b.busy

                            visible: running
                        }

                        Label {
                            Layout.alignment: Qt.AlignHCenter

                            text: root.b.busy
                                  ? "正在加载网格预览…"
                                  : "暂无网格预览"

                            color: theme.textSecondary

                            font.pixelSize: theme.fBody
                        }
                    }
                }

                RowLayout {
                    Layout.alignment: Qt.AlignHCenter
                    Layout.preferredHeight: 34

                    spacing: 10

                    ChartButton {
                        text: "上一页"

                        enabled: root.b.gridPage > 0
                                 && !root.b.busy

                        onClicked: {
                            root.b.setGridPage(root.b.gridPage - 1)

                            grid.positionViewAtBeginning()
                        }
                    }

                    Label {
                        Layout.minimumWidth: 68

                        text: root.b.gridPages > 0
                              ? (root.b.gridPage + 1)
                                + " / "
                                + root.b.gridPages
                              : "0 / 0"

                        color: theme.textSecondary

                        font.pixelSize: theme.fControl

                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }

                    ChartButton {
                        text: "下一页"

                        enabled: root.b.gridPage
                                 < root.b.gridPages - 1
                                 && !root.b.busy

                        onClicked: {
                            root.b.setGridPage(root.b.gridPage + 1)

                            grid.positionViewAtBeginning()
                        }
                    }
                }
            }
        }

        // ========================================================
        // 可折叠底部详情
        // 专注模式完全隐藏；窄窗口默认折叠。
        // ========================================================

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 1

            visible: !root.ui.compact

            color: theme.borderSubtle
        }

        Item {
            id: details

            Layout.fillWidth: true

            Layout.preferredHeight: root.displayedDetailsHeight
            Layout.minimumHeight: root.displayedDetailsHeight
            Layout.maximumHeight: root.displayedDetailsHeight

            visible: !root.ui.compact

            clip: true

            ColumnLayout {
                anchors.fill: parent

                spacing: 0

                RowLayout {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 36
                    Layout.minimumHeight: 36

                    Layout.leftMargin: 6
                    Layout.rightMargin: 6

                    spacing: 2

                    DetailTab {
                        text: "数据摘要"

                        selected: root.detailsExpanded
                                  && root.detailsTab === 0

                        onClicked: root.showDetails(0)
                    }

                    DetailTab {
                        text: "日期状态"

                        selected: root.detailsExpanded
                                  && root.detailsTab === 1

                        onClicked: root.showDetails(1)
                    }

                    Label {
                        visible: root.dateCount > 0

                        text: String(root.dateCount)

                        color: theme.textTertiary

                        font.pixelSize: theme.fCaption
                    }

                    Item {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0
                    }

                    Label {
                        visible: root.width >= 760
                                 && !root.ui.gridMode

                        text: "滚轮切换分组　Ctrl + 滚轮缩放"

                        color: theme.textTertiary

                        font.pixelSize: theme.fCaption

                        elide: Text.ElideRight
                    }

                    Label {
                        Layout.leftMargin: 8

                        visible: root.width >= 460

                        text: "已选择 "
                              + root.ui.selectedCount
                              + " 组"

                        color: theme.textSecondary

                        font.pixelSize: theme.fCaption
                    }

                    ChartButton {
                        text: root.detailsExpanded
                              ? "收起"
                              : "展开"

                        tip: root.detailsExpanded
                             ? "收起底部详情"
                             : "展开底部详情"

                        onClicked:
                            root.detailsExpanded =
                                !root.detailsExpanded
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 1

                    visible: root.detailsExpanded

                    color: theme.borderSubtle
                }

                StackLayout {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    Layout.minimumWidth: 0
                    Layout.minimumHeight: 0

                    Layout.leftMargin: 12
                    Layout.rightMargin: 10
                    Layout.topMargin: 5
                    Layout.bottomMargin: 5

                    visible: root.detailsExpanded

                    currentIndex: root.detailsTab

                    clip: true

                    // ------------------------------------------------
                    // 数据摘要：仅呈现桥接层已有的真实数据。
                    // ------------------------------------------------

                    Item {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumWidth: 0
                        Layout.minimumHeight: 0

                        RowLayout {
                            anchors.fill: parent

                            spacing: 16

                            ColumnLayout {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0

                                spacing: 5

                                Label {
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    text: root.ui.objectTitle

                                    color: theme.textPrimary

                                    font.pixelSize: theme.fBodyStrong
                                    font.bold: true

                                    textFormat: Text.PlainText
                                    elide: Text.ElideMiddle
                                }

                                Label {
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    text: root.ui.groupCount > 0
                                          ? "当前分组 "
                                            + (root.ui.currentGroup + 1)
                                            + " / "
                                            + root.ui.groupCount
                                          : "暂无数据分组"

                                    color: theme.textSecondary

                                    font.pixelSize: theme.fCaption

                                    elide: Text.ElideRight
                                }
                            }

                            ChartDivider {
                                Layout.preferredHeight: 34
                            }

                            ColumnLayout {
                                Layout.preferredWidth: 90

                                spacing: 4

                                Label {
                                    text: "日期记录"

                                    color: theme.textSecondary

                                    font.pixelSize: theme.fCaption
                                }

                                Label {
                                    text: root.dateCount + " 条"

                                    color: theme.textPrimary

                                    font.pixelSize: theme.fBodyStrong
                                    font.bold: true
                                }
                            }

                            ChartDivider {
                                Layout.preferredHeight: 34
                            }

                            ColumnLayout {
                                Layout.preferredWidth: 110

                                spacing: 4

                                Label {
                                    text: "已勾选分组"

                                    color: theme.textSecondary

                                    font.pixelSize: theme.fCaption
                                }

                                Label {
                                    text: root.ui.selectedCount
                                          + " / "
                                          + root.ui.validCount

                                    color: theme.accent

                                    font.pixelSize: theme.fBodyStrong
                                    font.bold: true
                                }
                            }
                        }
                    }

                    // ------------------------------------------------
                    // 日期状态：保留原有 text / color / tag 显示。
                    // ------------------------------------------------

                    Item {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumWidth: 0
                        Layout.minimumHeight: 0

                        ListView {
                            id: dateList

                            anchors.fill: parent

                            clip: true

                            boundsBehavior: Flickable.StopAtBounds

                            model: root.b.dateRows

                            spacing: 2

                            ScrollBar.vertical: ScrollBar {
                                policy: ScrollBar.AsNeeded
                            }

                            delegate: Rectangle {
                                id: dateRow

                                required property var modelData

                                readonly property bool tagged:
                                    Boolean(modelData.tag)

                                width: Math.max(
                                    0,
                                    dateList.width - 10
                                )

                                height: 25

                                radius: theme.radiusCtl

                                color: dateHover.hovered
                                       ? theme.surfaceHover
                                       : theme.transparent

                                RowLayout {
                                    anchors.fill: parent
                                    anchors.leftMargin: 6
                                    anchors.rightMargin: 6

                                    spacing: 10

                                    Label {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0

                                        text: String(
                                            dateRow.modelData.text || ""
                                        )

                                        color: dateRow.modelData.color
                                               || theme.textPrimary

                                        font.family: "Consolas"

                                        font.pixelSize: theme.fMono
                                        font.bold: dateRow.tagged

                                        textFormat: Text.PlainText

                                        elide: Text.ElideRight

                                        verticalAlignment:
                                            Text.AlignVCenter
                                    }

                                    Rectangle {
                                        visible: dateRow.tagged

                                        Layout.preferredWidth:
                                            Math.min(
                                                dateRow.width * 0.48,
                                                tagLabel.implicitWidth + 16
                                            )

                                        Layout.preferredHeight: 21

                                        radius: theme.radiusCtl

                                        color: theme.surfaceSubtle

                                        Label {
                                            id: tagLabel

                                            anchors.fill: parent

                                            anchors.leftMargin: 8
                                            anchors.rightMargin: 8

                                            text: dateRow.tagged
                                                  ? String(
                                                        dateRow.modelData.tag
                                                    )
                                                  : ""

                                            color: theme.textSecondary

                                            font.pixelSize: theme.fCaption

                                            textFormat: Text.PlainText

                                            elide: Text.ElideRight

                                            verticalAlignment:
                                                Text.AlignVCenter
                                        }
                                    }
                                }

                                HoverHandler {
                                    id: dateHover
                                }

                                ToolTip.visible:
                                    dateHover.hovered && dateRow.tagged

                                ToolTip.delay: 500

                                ToolTip.text:
                                    String(dateRow.modelData.text || "")
                                    + (
                                        dateRow.tagged
                                        ? "（"
                                          + String(dateRow.modelData.tag)
                                          + "）"
                                        : ""
                                    )
                            }
                        }

                        Label {
                            anchors.centerIn: parent

                            visible: dateList.count === 0

                            text: root.b.busy
                                  ? "正在更新日期状态…"
                                  : "当前分组暂无日期记录"

                            color: theme.textTertiary

                            font.pixelSize: theme.fCaption
                        }
                    }
                }
            }
        }
    }

    // ============================================================
    // 图表右键菜单、工具条导出菜单共用同一组操作。
    // ============================================================

    LgMenu {
        id: chartMenu

        LgMenuItem {
            text: "复制图像"

            enabled: root.currentImageReady

            onTriggered: root.b.copyImage()
        }

        LgMenuItem {
            text: "另存为 PNG 图片…"

            enabled: root.currentImageReady

            onTriggered: root.dialogs.saveChart("png")
        }

        MenuSeparator {}

        LgMenuItem {
            text: "另存为 SVG…"

            enabled: root.currentImageReady
                     && !!root.b.capabilities.vector

            onTriggered: root.dialogs.saveChart("svg")
        }

        LgMenuItem {
            text: "另存为 PDF…"

            enabled: root.currentImageReady
                     && !!root.b.capabilities.vector

            onTriggered: root.dialogs.saveChart("pdf")
        }

        MenuSeparator {}

        LgMenuItem {
            text: "导出数据为 CSV…"

            enabled: root.currentImageReady

            onTriggered: root.dialogs.saveChart("csv")
        }
    }
}
