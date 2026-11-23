#include <QtTest>
#include <QQmlApplicationEngine>
#include <QQmlContext>
#include <QQuickWindow>
#include <QQuickItem>
#include <QQuickStyle>
#include <QQuickWebEngineProfile>
#include <QtWebEngineQuick/qtwebenginequickglobal.h>
#include <QTemporaryDir>
#include <QWheelEvent>
#include <QJsonDocument>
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
    void originalAudioDecodesOffline() {
        const auto root = qEnvironmentVariable("AFTER_DARK_TEST_ROOT");
        QTemporaryDir dir; Backend backend(root, dir.filePath("settings.json"));
        backend.setMuted(false); backend.setVolume(0); backend.setAudioOwner(true);
        Content content(root); auto profile = QQuickWebEngineProfile::defaultProfile();
        profile->installUrlSchemeHandler("afterdark", &content);
        for (const auto &id : {"hula", "points", "toasters-40"}) {
            backend.select(id);
            QQmlApplicationEngine engine;
            engine.rootContext()->setContextProperty("backend", &backend);
            engine.load(QUrl::fromLocalFile(root + "/tests/AudioProbe.qml"));
            QVERIFY(!engine.rootObjects().isEmpty());
            auto window = engine.rootObjects().first();
            QTRY_VERIFY_WITH_TIMEOUT(window->property("finished").toBool(), 15000);
            auto status = QJsonDocument::fromJson(window->property("audioStatus").toString().toUtf8()).object();
            QVERIFY(status.value("error").toString().isEmpty());
            QVERIFY(status.value("decoded").toInt() > 0);
        }
        profile->removeUrlSchemeHandler(&content);
    }
    void searchConfigureApplyAndTranslate() {
        const auto root = qEnvironmentVariable("AFTER_DARK_TEST_ROOT");
        QTemporaryDir dir;
        Backend backend(root, dir.filePath("settings.json"), nullptr,
                        {"python3", root + "/tests/fake_integration.py", "--state", dir.filePath("idle.json")});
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
            QTRY_VERIFY(backend.integrationKnown()); QCOMPARE(backend.idleTimeout(), 150);
            auto toggle = win->findChild<QQuickItem *>("idle-override"); QVERIFY(toggle);
            QTest::mouseClick(win, Qt::LeftButton, Qt::NoModifier, toggle->mapToScene(QPointF(24, 24)).toPoint());
            QTRY_VERIFY(backend.idleOverride());
            auto lockToggle = win->findChild<QQuickItem *>("lock-override"); QVERIFY(lockToggle);
            QTest::mouseClick(win, Qt::LeftButton, Qt::NoModifier, lockToggle->mapToScene(QPointF(24, 24)).toPoint());
            QTRY_VERIFY(backend.lockOverride());
            auto timeout = win->findChild<QQuickItem *>("idle-timeout"); QVERIFY(timeout);
            QCOMPARE(timeout->property("displayText").toString(), QString("2.5"));
            QVERIFY(timeout->width() <= 110); QVERIFY(timeout->height() <= 34);
            timeout->forceActiveFocus();
            QTest::keyClick(win, Qt::Key_A, Qt::ControlModifier);
            QTest::keyClick(win, Qt::Key_5); QTest::keyClick(win, Qt::Key_Return);
            QTRY_COMPARE(backend.idleTimeout(), 300);
            QTest::mouseClick(win, Qt::LeftButton, Qt::NoModifier, timeout->mapToScene(QPointF(timeout->width() - 11, 8)).toPoint());
            QTRY_COMPARE(backend.idleTimeout(), 360);
            QTest::mouseClick(win, Qt::LeftButton, Qt::NoModifier, timeout->mapToScene(QPointF(timeout->width() - 11, 24)).toPoint());
            QTRY_COMPARE(backend.idleTimeout(), 300);
            QTRY_VERIFY(!backend.integrationBusy()); QTest::qWait(600);
            QFile idle(dir.filePath("idle.json")); QVERIFY(idle.open(QIODevice::ReadOnly));
            QCOMPARE(QJsonDocument::fromJson(idle.readAll()).object()["timeout"].toInt(), 300);
            QVERIFY(win->grabWindow().save("/tmp/after-dark-settings-tested.png"));
            auto search = win->findChild<QQuickItem *>("module-search"); QVERIFY(search);
            auto list = win->findChild<QQuickItem *>("module-list"); QVERIFY(list);
            const qreal beforeScroll = list->property("contentY").toReal();
            const auto wheelPoint = list->mapToScene(QPointF(100, 150));
            QWheelEvent wheel(wheelPoint, win->mapToGlobal(wheelPoint.toPoint()), QPoint(), QPoint(0, 120), Qt::NoButton, Qt::NoModifier, Qt::NoScrollPhase, false);
            QCoreApplication::sendEvent(win, &wheel);
            QTest::qWait(200);
            QVERIFY(list->property("contentY").toReal() < beforeScroll - 50);
            search->forceActiveFocus();
            QTest::keyClick(win, 'q'); QVERIFY(win->isVisible());
            QTest::keyClick(win, Qt::Key_A, Qt::ControlModifier);
            for (char key : QByteArray("Marbles")) QTest::keyClick(win, key);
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
            auto audio = win->findChild<QQuickItem *>("audio-enabled"); QVERIFY(audio);
            QTest::mouseClick(win, Qt::LeftButton, Qt::NoModifier, audio->mapToScene(QPointF(20, 20)).toPoint());
            QVERIFY(!backend.muted());
            backend.setVolume(0.35);
            QTest::mouseClick(win, Qt::LeftButton, Qt::NoModifier, apply->mapToScene(QPointF(35, 25)).toPoint());
            QTRY_VERIFY(!backend.dirty()); Backend reload(root, dir.filePath("settings.json"));
            QVERIFY(!reload.muted()); QCOMPARE(reload.volume(), 0.35);
            QCOMPARE(reload.selected(), QString("marbles")); QCOMPARE(reload.value("speed"), QString("fast"));
            QFile language(dir.filePath("language")); QVERIFY(language.open(QIODevice::WriteOnly)); language.write("da\n"); language.close();
            QTRY_COMPARE(translator.language(), QString("da"));
            backend.setIdleTimeout(150);
            QTRY_COMPARE(timeout->property("displayText").toString(), QString("2,5"));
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
    QQuickWebEngineProfile::defaultProfile()->setOffTheRecord(true);
    GuiTests tests; return QTest::qExec(&tests, argc, argv);
}
#include "gui_tests.moc"
