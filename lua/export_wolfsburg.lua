-- Wolfsburg AI Manager - FIFA 22 Live Editor data exporter
-- READ-ONLY: this script only reads career/database data and writes CSV files to Desktop.
-- It does NOT edit players, budgets, contracts, tactics, or the career save.
-- Requires FIFA 22 Live Editor v22.1.1.9 (or compatible build) and Manager Career mode.

local function safe_number(value)
    local n = tonumber(value)
    if n == nil then return "" end
    if n == math.floor(n) then return tostring(math.floor(n)) end
    return tostring(n)
end

local function csv(value)
    if value == nil then value = "" end
    local s = tostring(value)
    s = s:gsub('"', '""')
    return '"' .. s .. '"'
end

local function write_csv_row(file, values)
    local out = {}
    for i = 1, #values do
        out[i] = csv(values[i])
    end
    file:write(table.concat(out, ","), "\r\n")
end

local function field_value(row, field_name)
    if type(row) ~= "table" then return nil end
    local field = row[field_name]
    if type(field) == "table" then
        return field.value
    end
    return nil
end

local function get_pos_name(pos_id)
    local names = {
        [0] = "GK", [1] = "SW", [2] = "RWB", [3] = "RB",
        [4] = "RCB", [5] = "CB", [6] = "LCB", [7] = "LB",
        [8] = "LWB", [9] = "RDM", [10] = "CDM", [11] = "LDM",
        [12] = "RM", [13] = "RCM", [14] = "CM", [15] = "LCM",
        [16] = "LM", [17] = "RAM", [18] = "CAM", [19] = "LAM",
        [20] = "RF", [21] = "CF", [22] = "LF", [23] = "RW",
        [24] = "RS", [25] = "ST", [26] = "LS", [27] = "LW"
    }
    local n = tonumber(pos_id)
    if n == nil then return "" end
    return names[math.floor(n)] or ""
end

local function open_output(path)
    local file, err = io.open(path, "w")
    if not file then
        error("Не удалось создать файл: " .. path .. " | " .. tostring(err))
    end
    -- UTF-8 BOM helps Excel and Windows editors read UTF-8 correctly.
    file:write("\239\187\191")
    return file
end

local function main()
    if not IsInCM() then
        MessageBox("Wolfsburg AI Manager", "Сначала загрузи сохранение Manager Career Mode, затем запусти экспорт.")
        return
    end

    local user_team_id = GetUserTeamID()
    if not user_team_id or user_team_id == 0 then
        error("Live Editor не смог определить клуб пользователя.")
    end

    local team_name = GetTeamName(user_team_id) or "Unknown club"
    local career_date = GetCurrentDate() or { day = 0, month = 0, year = 0 }
    local transfer_budget = GetTransferBudget()

    local profile = os.getenv("USERPROFILE")
    if not profile or profile == "" then
        error("Не удалось определить USERPROFILE Windows.")
    end
    local desktop = profile .. "\\Desktop\\"

    -- Load DB snapshots through documented Live Editor read APIs.
    local players_rows = GetDBTableRows("players")
    local links_rows = GetDBTableRows("teamplayerlinks")

    local players_by_id = {}
    for i = 1, #players_rows do
        local row = players_rows[i]
        local player_id = tonumber(field_value(row, "playerid"))
        if player_id then
            players_by_id[math.floor(player_id)] = row
        end
    end

    local roster = {}
    local roster_ids = {}
    for i = 1, #links_rows do
        local link = links_rows[i]
        local team_id = tonumber(field_value(link, "teamid"))
        local player_id = tonumber(field_value(link, "playerid"))
        if team_id and player_id and math.floor(team_id) == math.floor(user_team_id) then
            player_id = math.floor(player_id)
            if not roster_ids[player_id] then
                roster_ids[player_id] = true
                local player_row = players_by_id[player_id]
                local position_id = field_value(player_row, "preferredposition1")
                local name = GetPlayerName(player_id) or ("Player " .. tostring(player_id))
                roster[#roster + 1] = {
                    player_id = player_id,
                    name = name,
                    position = get_pos_name(position_id),
                    position_id = safe_number(position_id),
                    preferred_position_2 = get_pos_name(field_value(player_row, "preferredposition2")),
                    preferred_position_3 = get_pos_name(field_value(player_row, "preferredposition3")),
                    preferred_position_4 = get_pos_name(field_value(player_row, "preferredposition4")),
                    has_development_plan = tostring((pcall(PlayerHasDevelopementPlan, player_id) and PlayerHasDevelopementPlan(player_id)) or false),
                    overall = safe_number(field_value(player_row, "overallrating")),
                    potential = safe_number(field_value(player_row, "potential")),
                    attack_workrate = safe_number(field_value(player_row, "attackingworkrate")),
                    defense_workrate = safe_number(field_value(player_row, "defensiveworkrate")),
                    skill_moves = safe_number(field_value(player_row, "skillmoves")),
                    weak_foot = safe_number(field_value(player_row, "weakfootabilitytypecode")),
                    acceleration = safe_number(field_value(player_row, "acceleration")),
                    sprint_speed = safe_number(field_value(player_row, "sprintspeed")),
                    stamina = safe_number(field_value(player_row, "stamina")),
                    strength = safe_number(field_value(player_row, "strength")),
                    dribbling = safe_number(field_value(player_row, "dribbling")),
                    short_passing = safe_number(field_value(player_row, "shortpassing")),
                    vision = safe_number(field_value(player_row, "vision")),
                    interceptions = safe_number(field_value(player_row, "interceptions")),
                    standing_tackle = safe_number(field_value(player_row, "standingtackle")),
                    sliding_tackle = safe_number(field_value(player_row, "slidingtackle")),
                    finishing = safe_number(field_value(player_row, "finishing")),
                    shot_power = safe_number(field_value(player_row, "shotpower")),
                    height = safe_number(field_value(player_row, "height")),
                    preferred_foot = safe_number(field_value(player_row, "preferredfoot"))
                }
            end
        end
    end

    table.sort(roster, function(a, b)
        local oa = tonumber(a.overall) or -1
        local ob = tonumber(b.overall) or -1
        if oa == ob then return a.name < b.name end
        return oa > ob
    end)

    -- Export current-season stats, aggregated across competitions for this club's current squad.
    local season_stats = {}
    local all_stats = GetPlayersStats()
    for i = 1, #all_stats do
        local stat = all_stats[i]
        local player_id = tonumber(stat.playerid)
        local team_id = tonumber(stat.teamid)
        local apps = tonumber(stat.app) or 0
        if player_id and team_id and math.floor(team_id) == math.floor(user_team_id)
            and roster_ids[math.floor(player_id)] and apps > 0 then
            player_id = math.floor(player_id)
            local item = season_stats[player_id]
            if not item then
                item = { apps = 0, goals = 0, assists = 0, clean_sheets = 0,
                         yellow = 0, red = 0, avg_total = 0, saves = 0, goals_conceded = 0 }
                season_stats[player_id] = item
            end
            item.apps = item.apps + apps
            item.goals = item.goals + (tonumber(stat.goals) or 0)
            item.assists = item.assists + (tonumber(stat.assists) or 0)
            item.clean_sheets = item.clean_sheets + (tonumber(stat.clean_sheets) or 0)
            item.yellow = item.yellow + (tonumber(stat.yellow) or 0)
            item.red = item.red + (tonumber(stat.red) or 0)
            item.avg_total = item.avg_total + (tonumber(stat.avg) or 0)
            item.saves = item.saves + (tonumber(stat.saves) or 0)
            item.goals_conceded = item.goals_conceded + (tonumber(stat.goals_conceded) or 0)
        end
    end

    local roster_path = desktop .. "WOLFSBURG_AI_ROSTER.csv"
    local stats_path = desktop .. "WOLFSBURG_AI_STATS.csv"
    local meta_path = desktop .. "WOLFSBURG_AI_META.csv"
    local schema_path = desktop .. "WOLFSBURG_AI_SCHEMA.csv"

    local roster_file = open_output(roster_path)
    write_csv_row(roster_file, {
        "player_id", "name", "position", "position_id", "preferred_position_2", "preferred_position_3", "preferred_position_4",
        "database_overall", "potential", "has_development_plan", "attack_workrate", "defense_workrate", "skill_moves", "weak_foot", "acceleration",
        "sprint_speed", "stamina", "strength", "dribbling", "short_passing", "vision",
        "interceptions", "standing_tackle", "sliding_tackle", "finishing", "shot_power",
        "height", "preferred_foot"
    })
    for i = 1, #roster do
        local p = roster[i]
        write_csv_row(roster_file, {
            p.player_id, p.name, p.position, p.position_id, p.preferred_position_2, p.preferred_position_3,
            p.preferred_position_4, p.overall, p.potential, p.has_development_plan, p.attack_workrate, p.defense_workrate, p.skill_moves, p.weak_foot, p.acceleration,
            p.sprint_speed, p.stamina, p.strength, p.dribbling, p.short_passing, p.vision,
            p.interceptions, p.standing_tackle, p.sliding_tackle, p.finishing, p.shot_power,
            p.height, p.preferred_foot
        })
    end
    roster_file:close()

    local stats_file = open_output(stats_path)
    write_csv_row(stats_file, {"player_id", "name", "apps", "goals", "assists", "goal_contributions", "avg_rating", "clean_sheets", "yellow_cards", "red_cards", "saves", "goals_conceded"})
    for i = 1, #roster do
        local p = roster[i]
        local s = season_stats[p.player_id]
        if s then
            local avg = ""
            if s.apps > 0 then avg = string.format("%.2f", (s.avg_total / s.apps) / 10) end
            write_csv_row(stats_file, {
                p.player_id, p.name, s.apps, s.goals, s.assists, s.goals + s.assists,
                avg, s.clean_sheets, s.yellow, s.red, s.saves, s.goals_conceded
            })
        end
    end
    stats_file:close()

    local meta_file = open_output(meta_path)
    write_csv_row(meta_file, {"key", "value"})
    write_csv_row(meta_file, {"club", team_name})
    write_csv_row(meta_file, {"team_id", user_team_id})
    write_csv_row(meta_file, {"career_date", string.format("%02d.%02d.%04d", career_date.day or 0, career_date.month or 0, career_date.year or 0)})
    write_csv_row(meta_file, {"transfer_budget_eur", transfer_budget or ""})
    write_csv_row(meta_file, {"roster_count", #roster})
    write_csv_row(meta_file, {"exported_at", os.date("%Y-%m-%d %H:%M:%S")})
    write_csv_row(meta_file, {"data_note", "overall/potential are read from the players database table; verify against in-game displayed OVR if development-plan overrides apply"})
    meta_file:close()

    -- Export selected schema field names to help adapt to this exact game/database build.
    local schema_file = open_output(schema_path)
    write_csv_row(schema_file, {"table_name", "field_name"})
    local schema_tables = {"players", "teamplayerlinks", "career_users", "default_teamsheets", "default_mentalities"}
    for t = 1, #schema_tables do
        local table_name = schema_tables[t]
        local ok, fields = pcall(GetDBTableFields, table_name)
        if ok and type(fields) == "table" then
            for i = 1, #fields do
                local field_name = fields[i].name or ""
                write_csv_row(schema_file, {table_name, field_name})
            end
        end
    end
    schema_file:close()

    -- Export a read-only DB inventory. This is used to discover youth/scout tables
    -- exposed by THIS particular Live Editor build; no rows are modified.
    local tables_path = desktop .. "WOLFSBURG_AI_DB_TABLES.csv"
    local fields_path = desktop .. "WOLFSBURG_AI_DB_FIELDS.csv"
    local tables_file = open_output(tables_path)
    local fields_file = open_output(fields_path)
    write_csv_row(tables_file, {"table_name"})
    write_csv_row(fields_file, {"table_name", "field_name", "description"})
    local ok_tables, db_names = pcall(GetDBTablesNames)
    local table_count = 0
    if ok_tables and type(db_names) == "table" then
        for i = 1, #db_names do
            local table_name = tostring(db_names[i])
            write_csv_row(tables_file, {table_name})
            table_count = table_count + 1
            local lower = string.lower(table_name)
            if string.find(lower, "youth", 1, true) or string.find(lower, "scout", 1, true)
                or string.find(lower, "academy", 1, true) then
                local ok_fields, fields = pcall(GetDBTableFields, table_name)
                if ok_fields and type(fields) == "table" then
                    for j = 1, #fields do
                        write_csv_row(fields_file, {table_name, fields[j].name or "", fields[j].description or ""})
                    end
                end
            end
        end
    end
    tables_file:close()
    fields_file:close()

    Log("Wolfsburg AI Manager v0.3: export completed. Squad players: " .. tostring(#roster) .. "; DB tables: " .. tostring(table_count))
    MessageBox("Wolfsburg AI Manager v0.3", "Экспорт завершён.\nСостав: " .. tostring(#roster) .. " игроков.\nТаблиц БД найдено: " .. tostring(table_count) .. ".\nВсе скрипты экспортёра работают только на чтение.")
end

local ok, err = pcall(main)
if not ok then
    Log("Wolfsburg AI Manager export error: " .. tostring(err))
    MessageBox("Wolfsburg AI Manager - ошибка", tostring(err))
end
