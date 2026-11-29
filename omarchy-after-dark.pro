QT += core gui qml quick quickcontrols2 webenginequick network
CONFIG += c++17 release
TARGET = omarchy-after-dark
TEMPLATE = app
HEADERS += src/modulesearch.h src/playerinput.h src/backend.h src/content.h src/theme.h src/translator.h
SOURCES += src/modulesearch.cpp src/main.cpp src/playerinput.cpp src/backend.cpp src/content.cpp src/theme.cpp src/translator.cpp
RESOURCES += src/resources.qrc
