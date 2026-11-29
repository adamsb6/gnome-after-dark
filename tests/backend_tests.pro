QT += core gui quick testlib webenginecore
CONFIG += c++17 testcase
TARGET = backend_tests
INCLUDEPATH += ../src
HEADERS += ../src/modulesearch.h ../src/playerinput.h ../src/backend.h ../src/theme.h ../src/translator.h ../src/content.h
SOURCES += ../src/modulesearch.cpp backend_tests.cpp ../src/playerinput.cpp ../src/backend.cpp ../src/theme.cpp ../src/translator.cpp ../src/content.cpp
RESOURCES += ../src/resources.qrc
