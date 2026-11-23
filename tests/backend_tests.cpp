#include <QtTest>
#include <QTemporaryDir>
#include <QJsonArray>
#include <QJsonDocument>
#include <QUrlQuery>
#include "backend.h"
#include "content.h"
#include "theme.h"
#include "translator.h"

class BackendTests : public QObject {
    Q_OBJECT
    QString root = qEnvironmentVariable("AFTER_DARK_TEST_ROOT");
private slots:
    void audioPreferencesPersistAndRespectOwnership() {
        QTemporaryDir dir; const auto path = dir.filePath("settings.json");
        Backend backend(root, path); QVERIFY(backend.muted());
        backend.setMuted(false); backend.setVolume(0.35); QVERIFY(backend.save());
        Backend reload(root, path); QVERIFY(!reload.muted()); QCOMPARE(reload.volume(), 0.35);
        QVERIFY(reload.hostScript().contains("\"enabled\":false"));
        reload.setAudioOwner(true); QVERIFY(reload.hostScript().contains("\"enabled\":true"));
        reload.setVolume(-1); reload.setVolume(2); QCOMPARE(reload.volume(), 0.35);
    }
    void defaultsAreReadOnlyUntilApply() {
        QTemporaryDir dir; const auto path = dir.filePath("settings.json");
        Backend backend(root, path);
        QVERIFY(backend.valid()); QCOMPARE(backend.modules().size(), 111);
        QVERIFY(!backend.dirty()); QVERIFY(!QFile::exists(path));
        backend.select("marbles"); backend.setValue("speed", "fast");
        QVERIFY(backend.dirty()); QVERIFY(!QFile::exists(path));
        backend.revert(); QCOMPARE(backend.selected(), "toasters"); QVERIFY(!backend.dirty());
    }
    void persistsPerModuleSettingsAndExplicitFalse() {
        QTemporaryDir dir; const auto path = dir.filePath("settings.json");
        Backend backend(root, path);
        backend.select("marbles"); backend.setValue("speed", "fast");
        backend.select("warp-ad");
        // Find a real boolean field instead of relying on a particular edition's slug.
        for (const auto &m : backend.modules()) for (const auto &f : m.toMap()["fields"].toList()) {
            if (f.toMap()["type"] == "boolean") {
                const auto id = m.toMap()["id"].toString(), key = f.toMap()["name"].toString();
                backend.select(id); backend.setValue(key, "no");
                QVERIFY(backend.save());
                Backend reload(root, path); QCOMPARE(reload.value(key), "no");
                QCOMPARE(QUrlQuery(reload.previewUrl()).queryItemValue(key), "no");
                reload.select("marbles"); QCOMPARE(reload.value("speed"), "fast"); return;
            }
        }
        QFAIL("No boolean options found");
    }
    void everyCatalogDefaultAndChoiceIsValid() {
        QTemporaryDir dir; Backend backend(root, dir.filePath("settings.json"));
        QString error;
        for (const auto &m : backend.modules()) {
            backend.select(m.toMap()["id"].toString());
            for (const auto &f : backend.fields()) {
                const auto field = f.toMap();
                const auto name = field["name"].toString();
                backend.setValue(name, field["default"].toString());
                QVERIFY2(backend.validate(backend.config(), error), qPrintable(error));
                const auto values = field["type"] == "boolean" ? QVariantList{"yes", "no"} : field["values"].toList();
                for (const auto &v : values) {
                    backend.setValue(name, v.toString());
                    QCOMPARE(backend.value(name), v.toString());
                    QVERIFY2(backend.validate(backend.config(), error), qPrintable(error));
                }
            }
        }
    }
    void invalidEditsAndFutureVersionsAreRejected() {
        QTemporaryDir dir; Backend backend(root, dir.filePath("settings.json"));
        backend.setValue("objects", "$(touch /tmp/nope)");
        QCOMPARE(backend.value("objects"), "squadron");
        backend.select("../../etc/passwd"); QCOMPARE(backend.selected(), "toasters");
        auto config = backend.config(); config["schemaVersion"] = 2;
        QVERIFY(!backend.replaceConfig(config));
        config = backend.config(); config["audio"] = QJsonObject{{"muted", false}, {"volume", 2}};
        QVERIFY(!backend.replaceConfig(config));
    }
    void customTextIsEncodedAndRoundTrips() {
        QTemporaryDir dir; Backend backend(root, dir.filePath("settings.json"));
        for (const auto &m : backend.modules()) for (const auto &f : m.toMap()["fields"].toList()) {
            if (!f.toMap()["editable"].toBool()) continue;
            backend.select(m.toMap()["id"].toString());
            const auto key = f.toMap()["name"].toString();
            const QString text = "<img src=\"https://example.invalid\"> & + café? #";
            backend.setValue(key, text);
            QCOMPARE(QUrlQuery(backend.previewUrl()).queryItemValue(key, QUrl::FullyDecoded), text);
            QVERIFY(backend.save()); Backend reload(root, dir.filePath("settings.json"));
            QCOMPARE(reload.value(key), text); return;
        }
        QFAIL("No custom text field found");
    }
    void malformedSettingsAreNeverOverwritten() {
        QTemporaryDir dir; const auto path = dir.filePath("settings.json");
        QFile file(path); QVERIFY(file.open(QIODevice::WriteOnly)); file.write("broken original"); file.close();
        Backend backend(root, path); QVERIFY(!backend.valid());
        backend.select("marbles"); QVERIFY(!backend.save());
        QVERIFY(file.open(QIODevice::ReadOnly)); QCOMPARE(file.readAll(), QByteArray("broken original"));
    }
    void concurrentWindowsDoNotOverwriteEachOther() {
        QTemporaryDir dir; const auto path = dir.filePath("settings.json");
        Backend first(root, path), second(root, path);
        first.select("marbles"); QVERIFY(first.save());
        second.setValue("objects", "swarm"); QVERIFY(!second.save());
        Backend reload(root, path); QCOMPARE(reload.selected(), QString("marbles"));
    }
    void contentCannotEscapeTheBundle() {
        QVERIFY(!Content::resolvePath(root, "/all/toasters.html").isEmpty());
        QVERIFY(Content::resolvePath(root, "/all/../../../../etc/passwd").isEmpty());
        QVERIFY(Content::resolvePath(root, "/desktop/catalog.json").isEmpty());
        QTemporaryDir dir; QDir(dir.path()).mkpath("all");
        QVERIFY(QFile::link("/etc/passwd", dir.filePath("all/passwd")));
        QVERIFY(Content::resolvePath(dir.path(), "/all/passwd").isEmpty());
    }
    void themeAndTranslationFallbacks() {
        QTemporaryDir dir; Theme theme(dir.path()); QCOMPARE(theme.accent(), QString("#FFD60A"));
        QFile language(dir.filePath("language")); QVERIFY(language.open(QIODevice::WriteOnly)); language.write("da\n"); language.close();
        Translator translator(language.fileName()); QCOMPARE(translator.translate("Main", "Apply"), QString("Anvend"));
        QVERIFY(translator.translate("Main", "Untranslated").isNull());
    }
    void completePaletteFollowsLightAndDarkChangesWithTheSameAccent() {
        QTemporaryDir dir; QDir(dir.path()).mkpath("theme");
        const auto path = dir.filePath("theme/colors.toml");
        auto write = [&](const QByteArray &data) { QFile file(path); QVERIFY(file.open(QIODevice::WriteOnly)); file.write(data); };
        write("mode = \"light\"\nbackground = \"#eff1f5\"\nforeground = \"#4c4f69\"\naccent = \"#1e66f5\"\n");
        Theme theme(dir.path()); QVERIFY(!theme.dark()); QCOMPARE(theme.background(), QString("#eff1f5"));
        QCOMPARE(theme.foreground(), QString("#4c4f69"));
        write("mode = \"dark\"\nbackground = \"#1e1e2e\"\nforeground = \"#cdd6f4\"\naccent = \"#1e66f5\"\n");
        QTRY_VERIFY(theme.dark()); QCOMPARE(theme.background(), QString("#1e1e2e"));
        QCOMPARE(theme.accent(), QString("#1e66f5")); QCOMPARE(theme.foreground(), QString("#cdd6f4"));
    }
    void realDesktopIsOptInAndOlderSettingsStillLoad() {
        QTemporaryDir dir; Backend backend(root, dir.filePath("settings.json"));
        QVERIFY(!backend.realScreen()); auto old = backend.config(); auto playback = old["playback"].toObject();
        playback.remove("realScreen"); old["playback"] = playback;
        QVERIFY(backend.replaceConfig(old)); QVERIFY(!backend.realScreen());
        backend.setRealScreen(true); QVERIFY(backend.save());
        Backend reload(root, dir.filePath("settings.json")); QVERIFY(reload.realScreen());
    }
};
QTEST_MAIN(BackendTests)
#include "backend_tests.moc"
