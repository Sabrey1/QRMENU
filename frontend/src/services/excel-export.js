import writeExcelFile from 'write-excel-file/browser'

export function exportCategories(records) {
  const fields = ['name', 'description', 'sort_order', 'is_active']
  return downloadWorkbook(records, fields, 'Categories', 'categories.xlsx')
}

export function exportMenuItems(items, categories) {
  const fields = ['name', 'category', 'price', 'description', 'image_url', 'sort_order', 'is_available', 'is_active']
  const names = new Map(categories.map(category => [String(category.id), category.name]))
  const records = items.map(item => ({
    ...item,
    category: names.get(String(item.category_id)),
    price: Number(item.price),
  }))
  return downloadWorkbook(records, fields, 'Menu items', 'menu-items.xlsx')
}

function downloadWorkbook(records, fields, sheet, filename) {
  const rows = records.map(record => fields.map(field => record[field] ?? null))
  return writeExcelFile([fields, ...rows], {
    sheet,
    columns: fields.map(() => ({ width: 24 })),
    stickyRowsCount: 1,
    worker: false,
  }).toFile(filename)
}
