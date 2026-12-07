-- Wolfsburg AI Manager v0.4 - Full Youth Academy / Scout export
-- READ ONLY. Does not hire/send scouts, generate reports, sign players, or edit career data.
-- Run in FIFA 22 Live Editor: F11 -> Lua Engine, with a Manager Career loaded.

local function val(row, key)
    if type(row) ~= "table" then return nil end
    local c = row[key]
    if type(c) == "table" then return c.value end
    return c
end
local function num(v) return tonumber(v) end
local function csv(v)
    if v == nil then v = "" end
    local s = tostring(v):gsub('"', '""')
    return '"' .. s .. '"'
end
local function row(f, values)
    local out = {}
    for i=1,#values do out[i] = csv(values[i]) end
    f:write(table.concat(out, ","), "\r\n")
end
local function open_csv(path)
    local f, err = io.open(path, "w")
    if not f then error("Cannot create " .. path .. ": " .. tostring(err)) end
    f:write("\239\187\191")
    return f
end
local function pos_name(id)
    local map = {
        [0]="GK",[1]="SW",[2]="RWB",[3]="RB",[4]="RCB",[5]="CB",[6]="LCB",[7]="LB",
        [8]="LWB",[9]="RDM",[10]="CDM",[11]="LDM",[12]="RM",[13]="RCM",[14]="CM",
        [15]="LCM",[16]="LM",[17]="RAM",[18]="CAM",[19]="LAM",[20]="RF",[21]="CF",
        [22]="LF",[23]="RW",[24]="RS",[25]="ST",[26]="LS",[27]="LW"
    }
    local n = tonumber(id)
    if not n then return "" end
    return map[math.floor(n)] or ""
end
local function safe_name(pid)
    local ok, name = pcall(GetPlayerName, pid)
    if ok and name and tostring(name) ~= "" then return tostring(name) end
    return "Player " .. tostring(pid)
end
local function safe_team(pid)
    local ok, teamid = pcall(GetTeamIdFromPlayerId, pid)
    if not ok or not teamid then return "", "" end
    local ok2, teamname = pcall(GetTeamName, teamid)
    return tostring(teamid), (ok2 and teamname) or ""
end
local function rows_or_empty(name)
    local ok, data = pcall(GetDBTableRows, name)
    if ok and type(data) == "table" then return data end
    return {}
end
local function fields_or_empty(name)
    local ok, data = pcall(GetDBTableFields, name)
    if ok and type(data) == "table" then return data end
    return {}
end

local ok, err = pcall(function()
    if not IsInCM() then
        MessageBox("Wolfsburg AI Manager", "Сначала загрузи карьеру менеджера.")
        return
    end
    ReloadDB()
    local profile = os.getenv("USERPROFILE")
    if not profile or profile == "" then error("USERPROFILE is unavailable") end
    local desktop = profile .. "\\Desktop\\"

    local scouts = rows_or_empty("career_scouts")
    local missions = rows_or_empty("career_scoutmission")
    local academy = rows_or_empty("career_youthplayers")
    local attrs = rows_or_empty("career_youthplayerattributes")
    local history = rows_or_empty("career_youthplayerhistory")
    local players = rows_or_empty("players")

    local player_by_id = {}
    for i=1,#players do
        local pid = num(val(players[i], "playerid"))
        if pid then player_by_id[math.floor(pid)] = players[i] end
    end

    local academy_ids = {}
    local academy_info = {}
    for i=1,#academy do
        local pid = num(val(academy[i], "playerid"))
        if pid then
            pid = math.floor(pid)
            academy_ids[pid] = true
            academy_info[pid] = academy[i]
        end
    end
    local history_by_id = {}
    for i=1,#history do
        local pid = num(val(history[i], "playerid"))
        if pid then history_by_id[math.floor(pid)] = history[i] end
    end
    local scout_by_id = {}
    for i=1,#scouts do
        local sid = num(val(scouts[i], "scoutid"))
        if sid then scout_by_id[math.floor(sid)] = scouts[i] end
    end
    local mission_by_id = {}
    for i=1,#missions do
        local sid = num(val(missions[i], "scoutid"))
        if sid then mission_by_id[math.floor(sid)] = missions[i] end
    end

    -- Current academy: career_youthplayers is joined with the players DB by playerid.
    local academy_file = open_csv(desktop .. "WOLFSBURG_AI_YOUTH_ACADEMY.csv")
    row(academy_file, {"player_id","name","position","position_2","position_3","age","overall","potential","team_id","team_name","months_in_squad","potential_variance","swing_low_potential","playertype","playertier","history_apps","history_goals","stamina","acceleration","sprintspeed","finishing","shortpassing","vision","standingtackle","interceptions","marking","dribbling","strength"})
    for i=1,#academy do
        local ar = academy[i]
        local pid = num(val(ar,"playerid"))
        if pid then
            pid = math.floor(pid)
            local pr = player_by_id[pid]
            local teamid, teamname = safe_team(pid)
            local h = history_by_id[pid]
            row(academy_file, {
                pid, safe_name(pid), pos_name(val(pr,"preferredposition1")), pos_name(val(pr,"preferredposition2")), pos_name(val(pr,"preferredposition3")),
                val(pr,"age"), val(pr,"overallrating"), val(pr,"potential"), teamid, teamname,
                val(ar,"monthsinsquad"), val(ar,"potentialvariance"), val(ar,"swinglowpotential"), val(ar,"playertype"), val(ar,"playertier"),
                val(h,"appearances"), val(h,"goals"), val(pr,"stamina"), val(pr,"acceleration"), val(pr,"sprintspeed"), val(pr,"finishing"),
                val(pr,"shortpassing"), val(pr,"vision"), val(pr,"standingtackle"), val(pr,"interceptions"), val(pr,"marking"), val(pr,"dribbling"), val(pr,"strength")
            })
        end
    end
    academy_file:close()

    -- Generated player pool: player IDs >= 280000 follow the convention used by the community regen/youth listing script.
    -- This is NOT guaranteed to be an active scout report. The app labels it separately.
    local pool_file = open_csv(desktop .. "WOLFSBURG_AI_GENERATED_POOL.csv")
    row(pool_file, {"player_id","name","position","position_2","position_3","age","overall","potential","team_id","team_name","in_academy","stamina","acceleration","sprintspeed","finishing","shortpassing","vision","standingtackle","interceptions","marking","dribbling","strength","nationality"})
    local pool_count = 0
    for pid, pr in pairs(player_by_id) do
        if pid >= 280000 then
            local teamid, teamname = safe_team(pid)
            row(pool_file, {
                pid, safe_name(pid), pos_name(val(pr,"preferredposition1")), pos_name(val(pr,"preferredposition2")), pos_name(val(pr,"preferredposition3")),
                val(pr,"age"), val(pr,"overallrating"), val(pr,"potential"), teamid, teamname, academy_ids[pid] and "yes" or "no",
                val(pr,"stamina"), val(pr,"acceleration"), val(pr,"sprintspeed"), val(pr,"finishing"), val(pr,"shortpassing"), val(pr,"vision"),
                val(pr,"standingtackle"), val(pr,"interceptions"), val(pr,"marking"), val(pr,"dribbling"), val(pr,"strength"), val(pr,"nationality")
            })
            pool_count = pool_count + 1
        end
    end
    pool_file:close()

    -- Scout contracts/attributes plus current missions. Enum values intentionally remain raw until mapped safely.
    local scouts_file = open_csv(desktop .. "WOLFSBURG_AI_SCOUTS.csv")
    row(scouts_file, {"scout_id","first_name","last_name","experience","knowledge","state","nationality","region_id","on_mission","mission_return_date","mission_playertype","mission_duration_id","mission_nationality"})
    for i=1,#scouts do
        local s = scouts[i]
        local sid = math.floor(num(val(s,"scoutid")) or -1)
        local m = mission_by_id[sid]
        row(scouts_file, {sid,val(s,"firstname"),val(s,"lastname"),val(s,"experience"),val(s,"knowledge"),val(s,"state"),val(s,"nationality"),val(s,"regionid"),m and "yes" or "no",
            val(m,"returningdate"),val(m,"playertype"),val(m,"durationid"),val(m,"nationality")})
    end
    scouts_file:close()

    local missions_file = open_csv(desktop .. "WOLFSBURG_AI_SCOUT_MISSIONS.csv")
    row(missions_file, {"scout_id","scout_name","returning_date_raw","playertype_raw","duration_id_raw","nationality_id_raw"})
    for i=1,#missions do
        local m = missions[i]
        local sid = math.floor(num(val(m,"scoutid")) or -1)
        local s = scout_by_id[sid]
        local nm = s and (tostring(val(s,"firstname") or "") .. " " .. tostring(val(s,"lastname") or "")) or ""
        row(missions_file, {sid,nm,val(m,"returningdate"),val(m,"playertype"),val(m,"durationid"),val(m,"nationality")})
    end
    missions_file:close()

    -- Export all attribute rows. Probe found no playerid column in this table; rows are not individual prospects.
    local attr_file = open_csv(desktop .. "WOLFSBURG_AI_YOUTH_ATTRIBUTE_ROWS.csv")
    local attr_fields = fields_or_empty("career_youthplayerattributes")
    local attr_headers = {}
    for i=1,#attr_fields do attr_headers[#attr_headers+1] = attr_fields[i].name or "" end
    if #attr_headers == 0 then attr_headers = {"row_number","playertype","playertier","potential","age"} end
    row(attr_file, attr_headers)
    for i=1,#attrs do
        local vals = {}
        for j=1,#attr_headers do vals[j] = val(attrs[i],attr_headers[j]) end
        row(attr_file, vals)
    end
    attr_file:close()

    local hist_file = open_csv(desktop .. "WOLFSBURG_AI_YOUTH_HISTORY.csv")
    row(hist_file, {"player_id","name","appearances","goals"})
    for i=1,#history do
        local pid = num(val(history[i],"playerid"))
        if pid then row(hist_file,{math.floor(pid),safe_name(math.floor(pid)),val(history[i],"appearances"),val(history[i],"goals")}) end
    end
    hist_file:close()

    local meta_file = open_csv(desktop .. "WOLFSBURG_AI_YOUTH_META.csv")
    row(meta_file, {"key","value"})
    row(meta_file, {"scouts_count",#scouts})
    row(meta_file, {"active_missions_count",#missions})
    row(meta_file, {"academy_players_count",#academy})
    row(meta_file, {"youth_attribute_rows_count",#attrs})
    row(meta_file, {"generated_player_pool_count",pool_count})
    row(meta_file, {"career_date",(function() local d=GetCurrentDate() or {}; return string.format("%02d.%02d.%04d",d.day or 0,d.month or 0,d.year or 0) end)()})
    row(meta_file, {"note_reports_table","No dedicated active scout-report table identified in the returned youth/scout table inventory; generated pool is not guaranteed to equal current reports."})
    row(meta_file, {"note_attributes","career_youthplayerattributes has no playerid field in this build; rows exported as unlinked records, not individual prospects."})
    meta_file:close()

    Log("WAM v0.4 youth export complete: academy="..#academy..", scouts="..#scouts..", missions="..#missions..", generated_pool="..pool_count)
    MessageBox("Wolfsburg AI Manager v0.4", "Молодёжная выгрузка завершена.\nАкадемия: "..#academy.."\nСкауты: "..#scouts.."\nМиссии: "..#missions.."\nПул сгенерированных игроков: "..pool_count.."\nФайлы сохранены на Рабочем столе. Данные не изменялись.")
end)
if not ok then
    Log("WAM v0.4 youth export error: " .. tostring(err))
    MessageBox("Wolfsburg AI Manager - ошибка молодёжного экспорта", tostring(err))
end
