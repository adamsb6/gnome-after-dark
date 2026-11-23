QT += core gui qml quick quickcontrols2 testlib webenginequick network
CONFIG += c++17 testcase
TARGET = gui_tests
INCLUDEPATH += ../src
HEADERS += ../src/backend.h ../src/content.h ../src/theme.h ../src/translator.h
SOURCES += gui_tests.cpp ../src/backend.cpp ../src/content.cpp ../src/theme.cpp ../src/translator.cpp
RESOURCES += ../src/resources.qrc
