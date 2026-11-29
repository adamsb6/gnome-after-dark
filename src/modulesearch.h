#pragma once
#include <QSortFilterProxyModel>
#include <QJsonObject>
#include <QList>

class ModuleRows;
class ModuleSearch : public QSortFilterProxyModel {
    Q_OBJECT
    Q_PROPERTY(QString query READ query WRITE setQuery NOTIFY filterChanged)
    Q_PROPERTY(bool includeCss READ includeCss WRITE setIncludeCss NOTIFY filterChanged)
    Q_PROPERTY(int count READ count NOTIFY filterChanged)
public:
    explicit ModuleSearch(QObject *parent = nullptr);
    void setModules(const QList<QJsonObject> &modules);
    QString query() const { return m_query; }
    bool includeCss() const { return m_includeCss; }
    int count() const { return rowCount(); }
    void setQuery(const QString &query);
    void setIncludeCss(bool value);
    Q_INVOKABLE int indexOf(const QString &id) const;
signals:
    void filterChanged();
protected:
    bool filterAcceptsRow(int row, const QModelIndex &parent) const override;
private:
    ModuleRows *m_rows;
    QString m_query, m_needle;
    bool m_includeCss = false;
};
