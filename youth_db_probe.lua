-- Wolfsburg AI Manager v0.3 - Youth Academy DB probe
-- READ ONLY. It does NOT create players, assign scouts, sign prospects, or edit the save.
-- Run in FIFA 22 Live Editor F11 -> Lua Engine while a Manager Career save is loaded.

local function csv(value)
    if value == nil then value = "" end
    local s = tostring(value):gsub('"', '""')
    return '"' .. s .. '"'
end
local function write_row(f, vals)
    local out = {}
    for i=1,#vals do out[i] = csv(vals[i]) end
    f:write(table.concat(out, ","), "\r\n")
end
local function value_of(cell)
    if type(cell) == "table" then return cell.value end
    return cell
end
local function safe_open(path)
    local f, err = io.open(path, "w")
    if not f then error("Cannot write " .. path .. ": " .. tostring(err)) end
    f:write("\239\187\191")
    return f
end

local ok, err = pcall(function()
    if not IsInCM() then
        MessageBox("Wolfsburg AI Manager", "Сначала загрузи Manager Career.")
        return
    end
    ReloadDB()
    local desktop = os.getenv("USERPROFILE") .. "\\Desktop\\"
    local tables_file = safe_open(desktop .. "WOLFSBURG_AI_YOUTH_TABLES.csv")
    local fields_file = safe_open(desktop .. "WOLFSBURG_AI_YOUTH_FIELDS.csv")
    local sample_file = safe_open(desktop .. "WOLFSBURG_AI_YOUTH_SAMPLES.csv")
    write_row(tables_file, {"table_name", "row_count", "matched_by_name"})
    write_row(fields_file, {"table_name", "field_name", "description"})
    write_row(sample_file, {"table_name", "row_number", "field_name", "value"})

    local names = GetDBTablesNames()
    local matched = 0
    for i=1,#names do
        local name = tostring(names[i])
        local low = string.lower(name)
        local is_youth = string.find(low, "youth", 1, true) or string.find(low, "scout", 1, true)
            or string.find(low, "academy", 1, true) or string.find(low, "ya_", 1, true)
        if is_youth then
            matched = matched + 1
            local ok_rows, rows = pcall(GetDBTableRows, name)
            local count = (ok_rows and type(rows) == "table") and #rows or -1
            write_row(tables_file, {name, count, "yes"})
            local ok_fields, fields = pcall(GetDBTableFields, name)
            if ok_fields and type(fields) == "table" then
                for j=1,#fields do
                    local fname = fields[j].name or ""
                    local desc = fields[j].description or ""
                    write_row(fields_file, {name, fname, desc})
                end
            end
            if ok_rows and type(rows) == "table" then
                -- Limit sample to first 5 rows and at most 40 fields per table.
                for r=1,math.min(#rows,5) do
                    local row = rows[r]
                    local nfields = 0
                    for fname, cell in pairs(row) do
                        if type(fname) == "string" and fname ~= "addr" then
                            write_row(sample_file, {name, r, fname, value_of(cell)})
                            nfields = nfields + 1
                            if nfields >= 40 then break end
                        end
                    end
                end
            end
        end
    end
    tables_file:close(); fields_file:close(); sample_file:close()
    Log("WAM youth DB probe finished. Matching tables: " .. tostring(matched))
    MessageBox("Wolfsburg AI Manager", "Диагностика завершена. Таблиц молодёжки/скаутов: " .. tostring(matched) .. ". CSV-файлы сохранены на Рабочем столе.")
end)
if not ok then
    Log("WAM youth DB probe error: " .. tostring(err))
    MessageBox("Wolfsburg AI Manager - ошибка диагностики", tostring(err))
end
