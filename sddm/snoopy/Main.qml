import QtQuick
import Qt5Compat.GraphicalEffects
import QtQuick.Controls.Basic as QQC

Item {
    id: root
    width: 1920
    height: 1080

    // Timers & System Logic
    Timer {
        interval: 1000
        running: true
        repeat: true
        onTriggered: {
            var d = new Date()
            timeLabel.text = Qt.formatDateTime(d, "hh:mm")
            dayLabel.text = Qt.formatDateTime(d, "ddd").toUpperCase()
            dateLabel.text = Qt.formatDateTime(d, "dd MMMM, yyyy")
            
            var hr = d.getHours()
            var greeting = "Good Evening"
            if (hr < 12) greeting = "Good Morning"
            else if (hr < 18) greeting = "Good Afternoon"
            
            greetingLabel.text = "<b> </b> " + greeting + ", " + userListId.currentText
        }
    }

    // Wallpaper
    Image {
        id: bg
        anchors.fill: parent
        source: config.background
        fillMode: Image.PreserveAspectCrop
        
        Rectangle {
            anchors.fill: parent
            color: Qt.rgba(0.10, 0.22, 0.28, 0.45)
        }
    }

    FastBlur {
        id: bgBlur
        anchors.fill: bg
        source: bg
        radius: 64
        visible: false
    }

    Item {
        anchors.centerIn: parent

        // =======================
        // LEFT COLUMN (-200)
        // =======================

        // 1. LOGIN CARD
        BlurredCard {
            width: 360; height: 380; radius: 25
            blurSource: bgBlur
            absoluteX: 580; absoluteY: 190
            color: Qt.rgba(0.10, 0.22, 0.28, 0.45)
            anchors.centerIn: parent
            anchors.horizontalCenterOffset: -200
            anchors.verticalCenterOffset: -160

            Text {
                text: sddm.hostName
                color: "#CFE8EE"
                font.pixelSize: 14; font.family: "JetBrainsMono Nerd Font"
                anchors.centerIn: parent
                anchors.verticalCenterOffset: -140
            }
            Text {
                text: "Log in"
                color: "#FFF8E8"
                font.pixelSize: 42; font.family: "JetBrainsMono Nerd Font"
                anchors.centerIn: parent
                anchors.verticalCenterOffset: -80
            }
            
            // Username Dropdown Wrapper
            QQC.ComboBox {
                id: userListId
                width: 320; height: 70
                anchors.centerIn: parent
                anchors.verticalCenterOffset: 30
                model: userModel
                textRole: "name"
                currentIndex: userModel.lastIndex

                background: Rectangle {
                    color: "#E8604C"
                    radius: 20
                }

                contentItem: Item {
                    Text {
                        text: "username <b></b>"
                        color: "#3A2E2E"
                        font.pixelSize: 10; font.family: "JetBrainsMono Nerd Font"
                        anchors.top: parent.top
                        anchors.left: parent.left
                        anchors.topMargin: 10
                        anchors.leftMargin: 20
                    }
                    
                    Text {
                        text: "<b>" + userListId.currentText + "</b>"
                        color: "#3A2E2E"
                        font.pixelSize: 18; font.family: "JetBrainsMono Nerd Font"
                        anchors.bottom: parent.bottom
                        anchors.left: parent.left
                        anchors.bottomMargin: 14
                        anchors.leftMargin: 20
                    }
                }

                delegate: QQC.ItemDelegate {
                    highlighted: userListId.highlightedIndex === index
                    width: userListId.width
                    height: 50
                    contentItem: Text {
                        text: "<b>" + model.name + "</b>"
                        color: highlighted ? "#FFF8E8" : "#3A2E2E"
                        font.pixelSize: 18; font.family: "JetBrainsMono Nerd Font"
                        verticalAlignment: Text.AlignVCenter
                        anchors.left: parent.left
                        anchors.leftMargin: 20
                    }
                    background: Rectangle {
                        color: parent.highlighted ? Qt.rgba(0.10,0.22,0.28,0.45) : "transparent"
                        radius: 15
                    }
                }

                popup: QQC.Popup {
                    y: userListId.height + 5
                    width: userListId.width
                    implicitHeight: contentItem.implicitHeight
                    padding: 10

                    contentItem: ListView {
                        clip: true
                        implicitHeight: contentHeight
                        model: userListId.popup.visible ? userListId.delegateModel : null
                        currentIndex: userListId.highlightedIndex
                    }

                    background: Rectangle {
                        color: "#E8604C"
                        radius: 20
                        layer.enabled: true
                        layer.effect: DropShadow {
                            radius: 8
                            color: Qt.rgba(0.10,0.22,0.28,0.6)
                        }
                    }
                }
            }

            // Password Field Wrapper
            Rectangle {
                width: 320; height: 70; radius: 20
                color: "#E8604C"
                anchors.centerIn: parent
                anchors.verticalCenterOffset: 120
                z: 3

                Text {
                    text: "password"
                    color: "#3A2E2E"
                    font.pixelSize: 10; font.family: "JetBrainsMono Nerd Font"
                    anchors.top: parent.top
                    anchors.left: parent.left
                    anchors.topMargin: 10
                    anchors.leftMargin: 20
                }

                TextInput {
                    id: passwordInput
                    anchors.fill: parent
                    anchors.leftMargin: 20
                    anchors.rightMargin: 20
                    anchors.bottomMargin: 8
                    anchors.topMargin: 25
                    verticalAlignment: TextInput.AlignVCenter
                    horizontalAlignment: TextInput.AlignLeft
                    color: "#3A2E2E"
                    font.pixelSize: 26; font.family: "JetBrainsMono Nerd Font"
                    font.letterSpacing: 4
                    echoMode: TextInput.Password
                    passwordCharacter: "●"
                    focus: true
                    onAccepted: {
                        sddm.login(userListId.currentText, passwordInput.text, sessionListId.currentIndex)
                    }
                }
            }
        }

        // 2. CLOCK CARD
        BlurredCard {
            width: 360; height: 160; radius: 25
            blurSource: bgBlur
            absoluteX: 580; absoluteY: 600
            color: Qt.rgba(0.10, 0.22, 0.28, 0.45)
            anchors.centerIn: parent
            anchors.horizontalCenterOffset: -200
            anchors.verticalCenterOffset: 140

            Text {
                id: timeLabel
                text: "<b>00:00</b>"
                color: "#FFF8E8"
                font.pixelSize: 72; font.family: "JetBrainsMono Nerd Font"
                anchors.centerIn: parent
                anchors.verticalCenterOffset: -15
            }
            Text {
                id: greetingLabel
                text: "<b> </b> Welcome back"
                color: "#CFE8EE"
                font.pixelSize: 14; font.family: "JetBrainsMono Nerd Font"
                anchors.centerIn: parent
                anchors.verticalCenterOffset: 55
            }
        }

        // =======================
        // RIGHT COLUMN (200)
        // =======================

        // 3. PROFILE CARD
        BlurredCard {
            width: 360; height: 380; radius: 25
            blurSource: bgBlur
            absoluteX: 980; absoluteY: 190
            color: Qt.rgba(0.10, 0.22, 0.28, 0.45)
            anchors.centerIn: parent
            anchors.horizontalCenterOffset: 200
            anchors.verticalCenterOffset: -160
            z: 1

            Image {
                source: "assets/avatar.jpg"
                width: 120; height: 120
                anchors.centerIn: parent
                anchors.verticalCenterOffset: -100
                fillMode: Image.PreserveAspectCrop
                layer.enabled: true
                layer.effect: OpacityMask {
                    maskSource: Rectangle {
                        width: 120; height: 120; radius: 20
                    }
                }
                
                Rectangle {
                    anchors.fill: parent
                    color: "transparent"
                    border.width: 4
                    border.color: "#E8604C"
                    radius: 20
                }
            }

            Text {
                id: dayLabel
                text: "<b>DAY</b>"
                color: "#FFF8E8"
                font.pixelSize: 38; font.family: "JetBrainsMono Nerd Font"
                anchors.centerIn: parent
                anchors.verticalCenterOffset: 10
            }
            Text {
                id: dateLabel
                text: "Date"
                color: "#CFE8EE"
                font.pixelSize: 14; font.family: "JetBrainsMono Nerd Font"
                anchors.centerIn: parent
                anchors.verticalCenterOffset: 60
            }
        }

        // 4. SYSTEM CARD
        BlurredCard {
            width: 360; height: 320; radius: 25
            blurSource: bgBlur
            absoluteX: 980; absoluteY: 520
            color: Qt.rgba(0.10, 0.22, 0.28, 0.7)
            anchors.centerIn: parent
            anchors.horizontalCenterOffset: 200
            anchors.verticalCenterOffset: 140
            z: 10 

            layer.enabled: true
            layer.effect: DropShadow {
                horizontalOffset: 0
                verticalOffset: 0
                radius: 6
                samples: 12
                color: Qt.rgba(0.10, 0.22, 0.28, 0.6)
            }

            // Operating System Metadata
            Text {
                text: " <b></b> "
                color: "#E8604C"
                font.pixelSize: 22; font.family: "JetBrainsMono Nerd Font"
                anchors.centerIn: parent
                anchors.verticalCenterOffset: -130
            }
            Text {
                text: "Arch Linux"
                color: "#FFF8E8"
                font.pixelSize: 18; font.family: "JetBrainsMono Nerd Font"
                anchors.centerIn: parent
                anchors.verticalCenterOffset: -95
            }
            Text {
                text: sddm.hostName + " Environment"
                color: "#CFE8EE"
                font.pixelSize: 12; font.family: "JetBrainsMono Nerd Font"
                anchors.centerIn: parent
                anchors.verticalCenterOffset: -75
            }

            // Power Control Pill (Left)
            Rectangle {
                width: 150; height: 75; radius: 20
                color: "#F9D548"
                anchors.centerIn: parent
                anchors.horizontalCenterOffset: -85
                anchors.verticalCenterOffset: -10
                
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: sddm.reboot()
                }
            }
            Text {
                text: "<b></b>"
                color: "#3A2E2E"
                font.pixelSize: 18; font.family: "JetBrainsMono Nerd Font"
                anchors.centerIn: parent
                anchors.horizontalCenterOffset: -85
                anchors.verticalCenterOffset: -20
                z: 2
            }
            Text {
                text: "Restart"
                color: "#3A2E2E"
                font.pixelSize: 12; font.family: "JetBrainsMono Nerd Font"
                anchors.centerIn: parent
                anchors.horizontalCenterOffset: -85
                anchors.verticalCenterOffset: 5
                z: 2
            }

            // Power Control Pill (Right)
            Rectangle {
                width: 150; height: 75; radius: 20
                color: "#F9D548"
                anchors.centerIn: parent
                anchors.horizontalCenterOffset: 85
                anchors.verticalCenterOffset: -10
                
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: sddm.powerOff()
                }
            }
            Text {
                text: "<b></b>"
                color: "#3A2E2E"
                font.pixelSize: 18; font.family: "JetBrainsMono Nerd Font"
                anchors.centerIn: parent
                anchors.horizontalCenterOffset: 85
                anchors.verticalCenterOffset: -20
                z: 2
            }
            Text {
                text: "Shutdown"
                color: "#3A2E2E"
                font.pixelSize: 12; font.family: "JetBrainsMono Nerd Font"
                anchors.centerIn: parent
                anchors.horizontalCenterOffset: 85
                anchors.verticalCenterOffset: 5
                z: 2
            }

            // Session Selector Block
            Rectangle {
                width: 320; height: 100; radius: 25
                color: "#E8604C"
                anchors.centerIn: parent
                anchors.verticalCenterOffset: 95

                QQC.ComboBox {
                    id: sessionListId
                    anchors.fill: parent
                    model: sessionModel
                    textRole: "name"
                    currentIndex: sessionModel.lastIndex

                    background: Rectangle {
                        color: "transparent"
                    }

                    contentItem: Item {
                        Text {
                            text: "Desktop Environment <b></b>"
                            color: "#3A2E2E"
                            font.pixelSize: 10; font.family: "JetBrainsMono Nerd Font"
                            anchors.horizontalCenter: parent.horizontalCenter
                            anchors.top: parent.top
                            anchors.topMargin: 15
                        }
                        Text {
                            text: "<b>" + sessionListId.currentText + "</b>"
                            color: "#3A2E2E"
                            font.pixelSize: 20; font.family: "JetBrainsMono Nerd Font"
                            anchors.centerIn: parent
                            anchors.verticalCenterOffset: 10
                        }
                    }

                    delegate: QQC.ItemDelegate {
                        highlighted: sessionListId.highlightedIndex === index
                        width: sessionListId.width
                        height: 50
                        contentItem: Text {
                            text: "<b>" + model.name + "</b>"
                            color: highlighted ? "#FFF8E8" : "#3A2E2E"
                            font.pixelSize: 18; font.family: "JetBrainsMono Nerd Font"
                            verticalAlignment: Text.AlignVCenter
                            horizontalAlignment: Text.AlignHCenter
                        }
                        background: Rectangle {
                            color: parent.highlighted ? Qt.rgba(0.10,0.22,0.28,0.45) : "transparent"
                            radius: 15
                        }
                    }

                    popup: QQC.Popup {
                        y: sessionListId.height + 5
                        width: sessionListId.width
                        implicitHeight: contentItem.implicitHeight
                        padding: 10

                        contentItem: ListView {
                            clip: true
                            implicitHeight: contentHeight
                            model: sessionListId.popup.visible ? sessionListId.delegateModel : null
                            currentIndex: sessionListId.highlightedIndex
                        }

                        background: Rectangle {
                            color: "#E8604C"
                            radius: 20
                            layer.enabled: true
                            layer.effect: DropShadow {
                                radius: 8
                                color: Qt.rgba(0.10,0.22,0.28,0.6)
                            }
                        }
                    }
                }
            }
            
            // SDDM Required Battery Connection Engine
            Connections {
                target: sddm
                function onLoginSucceeded() {}
                function onLoginFailed() {
                    passwordInput.text = ""
                    passwordInput.color = "#E8604C"
                }
            }
        }
    }
}
