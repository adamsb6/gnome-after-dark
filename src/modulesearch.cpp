#include "modulesearch.h"
#include <QAbstractListModel>

class ModuleRows : public QAbstractListModel {
public:
    enum Role { Id = Qt::UserRole + 1, Name, Edition, Kind };
    struct Row { QString id, name, edition, kind, search; };
    QList<Row> rows;
    using QAbstractListModel::QAbstractListModel;
    int rowCount(const QModelIndex &parent = {}) const override { return parent.isValid() ? 0 : rows.size(); }
    QHash<int, QByteArray> roleNames() const override {
        return {{Id,"moduleId"},{Name,"moduleName"},{Edition,"edition"},{Kind,"kind"}};
    }
    QVariant data(const QModelIndex &index, int role) const override {
        if (!index.isValid() || index.row() < 0 || index.row() >= rows.size()) return {};
        const auto &row = rows.at(index.row());
        switch (role) { case Id:return row.id; case Name:return row.name; case Edition:return row.edition; case Kind:return row.kind; }
        return {};
    }
    void setModules(const QList<QJsonObject> &modules) {
        beginResetModel(); rows.clear(); rows.reserve(modules.size());
        for (const auto &module : modules) {
            Row row{module["id"].toString(),module["name"].toString(),module["edition"].toString(),module["kind"].toString(),{}};
            row.search=(row.name+' '+row.edition).toCaseFolded(); rows.append(row);
        }
        endResetModel();
    }
};

ModuleSearch::ModuleSearch(QObject *parent) : QSortFilterProxyModel(parent), m_rows(new ModuleRows(this)) {
    setSourceModel(m_rows);
}
void ModuleSearch::setModules(const QList<QJsonObject> &modules) { m_rows->setModules(modules); emit filterChanged(); }
void ModuleSearch::setQuery(const QString &query) {
    if (m_query == query) return;
    const auto needle=query.trimmed().toCaseFolded();
    if (needle != m_needle) {
        beginFilterChange(); m_query=query; m_needle=needle; endFilterChange(Direction::Rows);
    } else m_query=query;
    emit filterChanged();
}
void ModuleSearch::setIncludeCss(bool value) {
    if (m_includeCss == value) return;
    beginFilterChange(); m_includeCss=value; endFilterChange(Direction::Rows); emit filterChanged();
}
bool ModuleSearch::filterAcceptsRow(int row, const QModelIndex &) const {
    const auto &entry=m_rows->rows.at(row);
    return (m_includeCss || entry.kind != "css") && (m_needle.isEmpty() || entry.search.contains(m_needle));
}
int ModuleSearch::indexOf(const QString &id) const {
    for (int i=0;i<rowCount();i++) if (m_rows->rows.at(mapToSource(index(i,0)).row()).id==id) return i;
    return -1;
}
