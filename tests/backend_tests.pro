QT += core gui quick testlib webenginecore
CONFIG += c++17 testcase
TARGET = backend_tests
INCLUDEPATH += ../src
HEADERS += ../src/backend.h ../src/theme.h ../src/translator.h ../src/content.h
SOURCES += backend_tests.cpp ../src/backend.cpp ../src/theme.cpp ../src/translator.cpp ../src/content.cpp
RESOURCES += ../src/resources.qrc
