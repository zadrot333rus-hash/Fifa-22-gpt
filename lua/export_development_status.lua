-- READ ONLY: exports whether each user-club player has an active development-plan data record.
-- The Live Editor API does NOT expose the selected plan name; this is only a yes/no flag.
local function csv(v)
    if v == nil then v = "" end
    return '"' .. tostring(v):gsub('"','""') .. '"'
end
local function val(row, key)
    local cell = row and row[key]
    if type(cell) == "table" then return cell.value end
    return nil
end
local function pos(id)
    local m={[0]="GK",[2]="RWB",[3]="RB",[4]="RCB",[5]="CB",[6]="LCB",[7]="LB",[8]="LWB",[9]="RDM",[10]="CDM",[11]="LDM",[12]="RM",[13]="RCM",[14]="CM",[15]="LCM",[16]="LM",[17]="RAM",[18]="CAM",[19]="LAM",[20]="RF",[21]="CF",[22]="LF",[23]="RW",[24]="RS",[25]="ST",[26]="LS",[27]="LW"}
    return m[tonumber(id)] or ""
end
local ok, err = pcall(function()
    if not IsInCM() then error("Load Manager Career first") end
    ReloadDB()
    local team = GetUserTeamID()
    local players = GetDBTableRows("players")
    local links = GetDBTableRows("teamplayerlinks")
    local byid = {}
    for i=1,#players do byid[tonumber(val(players[i],"playerid"))] = players[i] end
    local path = os.getenv("USERPROFILE") .. "\\Desktop\\WOLFSBURG_AI_DEVELOPMENT.csv"
    local f = assert(io.open(path,"w")); f:write("\239\187\191")
    f:write("player_id,name,position,has_development_plan\r\n")
    for i=1,#links do
        local tid = tonumber(val(links[i],"teamid")); local pid = tonumber(val(links[i],"playerid"))
        if tid == tonumber(team) and pid and byid[pid] then
            local ok_plan, has = pcall(PlayerHasDevelopementPlan, pid)
            local flag = (ok_plan and has == true) and "true" or "false"
            f:write(table.concat({csv(pid),csv(GetPlayerName(pid)),csv(pos(val(byid[pid],"preferredposition1"))),csv(flag)},","),"\r\n")
        end
    end
    f:close()
    MessageBox("Wolfsburg AI Manager","Статус планов развития экспортирован. Это только наличие записи, не название выбранного плана.")
end)
if not ok then Log("WAM development export error: "..tostring(err)); MessageBox("Ошибка",tostring(err)) end
