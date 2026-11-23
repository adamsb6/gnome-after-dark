#include <QtTest>
#include <QQmlApplicationEngine>
#include <QQmlContext>
#include <QQuickWindow>
#include <QQuickItem>
#include <QQuickStyle>
#include <QQuickWebEngineProfile>
#include <QtWebEngineQuick/qtwebenginequickglobal.h>
#include <QTemporaryDir>
#include "backend.h"
#include "content.h"
#include "theme.h"
#include "translator.h"

class GuiTests : public QObject {
    Q_OBJECT
    static QQuickItem *findItem(QQuickItem *item, const QString &name) {
        if (item->objectName() == name) return item;
        for (auto child : item->childItems()) if (auto result = findItem(child, name)) return result;
        return nullptr;
    }
private slots:
    void searchConfigureApplyAndTranslate() {
        const auto root = qEnvironmentVariable("AFTER_DARK_TEST_ROOT");
        QTemporaryDir dir; Backend backend(root, dir.filePath("settings.json"));
        Theme theme(dir.path()); Translator translator(dir.filePath("language"));
        qApp->installTranslator(&translator);
        Content content(root);
        auto profile = QQuickWebEngineProfile::defaultProfile();
        profile->installUrlSchemeHandler("afterdark", &content);
        {
            QQmlApplicationEngine engine;
            connect(&translator, &Translator::changed, &engine, &QQmlEngine::retranslate);
            engine.rootContext()->setContextProperty("backend", &backend);
            engine.rootContext()->setContextProperty("theme", &theme);
            engine.rootContext()->setContextProperty("translator", &translator);
            engine.load(QUrl("qrc:/Main.qml"));
            QVERIFY(!engine.rootObjects().isEmpty());
            auto win = qobject_cast<QQuickWindow *>(engine.rootObjects().first()); QVERIFY(win);
            QTest::qWait(2500);
            QVERIFY(win->grabWindow().save("/tmp/after-dark-settings-tested.png"));
            auto search = win->findChild<QQuickItem *>("module-search"); QVERIFY(search);
            search->forceActiveFocus();
            QTest::keyClick(win, 'q'); QVERIFY(win->isVisible());
            QTest::keyClick(win, Qt::Key_A, Qt::ControlModifier);
            for (char key : QByteArray("Marbles")) QTest::keyClick(win, key);
            auto list = win->findChild<QQuickItem *>("module-list"); QVERIFY(list);
            QTRY_COMPARE(list->property("count").toInt(), 3);
            QTest::mouseClick(win, Qt::LeftButton, Qt::NoModifier, list->mapToScene(QPointF(100, 22)).toPoint());
            QTRY_COMPARE(backend.selected(), QString("marbles"));
            QQuickItem *combo = nullptr;
            QTRY_VERIFY((combo = findItem(win->contentItem(), "option-speed")) != nullptr);
            QTest::qWait(350);
            QVERIFY(win->grabWindow().save("/tmp/after-dark-before-combo.png"));
            combo->forceActiveFocus();
            QTest::mouseClick(win, Qt::LeftButton, Qt::NoModifier, combo->mapToScene(QPointF(100, 25)).toPoint());
            QTest::qWait(250); QTest::keyClick(win, Qt::Key_End); QTest::keyClick(win, Qt::Key_Return);
            QTRY_COMPARE(backend.value("speed"), QString("fast"));
            QTest::qWait(350);
            auto apply = win->findChild<QQuickItem *>("apply"); QVERIFY(apply);
            QTest::mouseClick(win, Qt::LeftButton, Qt::NoModifier, apply->mapToScene(QPointF(35, 25)).toPoint());
            QTRY_VERIFY(!backend.dirty()); Backend reload(root, dir.filePath("settings.json"));
            QCOMPARE(reload.selected(), QString("marbles")); QCOMPARE(reload.value("speed"), QString("fast"));
            QFile language(dir.filePath("language")); QVERIFY(language.open(QIODevice::WriteOnly)); language.write("da\n"); language.close();
            QTRY_COMPARE(translator.language(), QString("da"));
            QTest::qWait(750); QVERIFY(win->grabWindow().save("/tmp/after-dark-danish.png"));
            win->close();
        }
        profile->removeUrlSchemeHandler(&content);
        qApp->removeTranslator(&translator);
    }
};

int main(int argc, char **argv) {
    Content::registerScheme(); QtWebEngineQuick::initialize();
    QGuiApplication app(argc, argv); QQuickStyle::setStyle("Material");
    GuiTests tests; return QTest::qExec(&tests, argc, argv);
}
#include "gui_tests.moc"
