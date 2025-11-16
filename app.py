import discord
from discord.ext import commands
from discord import app_commands
from typing import Literal

# --- 設置常量 (您的 ID) ---
# 擁有 /客服建立 (以及關閉頻道) 指令權限的身分組 ID
ALLOWED_ROLES_IDS = [
    1438299983437889617, 
    1438819050447966319, 
    1438833089219657738
]
# 新成員自動給予/點擊按鈕獲得的身分組 ID
DEFAULT_ROLE_ID = 1438189565096497284
# 發送歡迎訊息的頻道 ID (此為發送訊息的目標頻道)
WELCOME_CHANNEL_ID = 1438856080762474577
# 規則頻道 ID (此為訊息中要連結的目標頻道)
RULES_CHANNEL_ID = 1438543095212802148 
# 建立私人頻道的類別 (Category) ID
EXAM_CATEGORY_ID = 1438557142293413918

# 設置權限意圖 (Intents)
intents = discord.Intents.default()
# 必須開啟 Server Members Intent，才能進行身分組操作和處理 on_member_join
intents.members = True 

# 設置指令前綴
bot = commands.Bot(command_prefix="!", intents=intents)

# --- 頻道關閉按鈕與確認機制 (客服系統) ---

class CloseConfirmButton(discord.ui.Button):
    def __init__(self, channel_to_delete: discord.TextChannel):
        super().__init__(label="確認關閉並刪除頻道", style=discord.ButtonStyle.danger)
        self.channel_to_delete = channel_to_delete

    async def callback(self, interaction: discord.Interaction):
        # 刪除頻道
        try:
            await interaction.response.edit_message(content="頻道關閉中...", view=None)
            await self.channel_to_delete.delete(reason=f"客服頻道關閉 by {interaction.user.name}")
        except discord.Forbidden:
            await interaction.edit_original_response(
                content="❌ Bot 權限不足，無法刪除此頻道。請檢查 Bot 權限。", 
                ephemeral=True
            )
        except Exception as e:
            await interaction.edit_original_response(
                content=f"❌ 刪除頻道時發生錯誤: {e}", 
                ephemeral=True
            )


class CloseConfirmView(discord.ui.View):
    def __init__(self, channel_to_delete: discord.TextChannel):
        super().__init__(timeout=None) 
        self.add_item(CloseConfirmButton(channel_to_delete))


class CloseButton(discord.ui.Button):
    def __init__(self):
        super().__init__(label="關閉客服頻道", style=discord.ButtonStyle.secondary, emoji="🔒", custom_id="close_ticket_button")

    async def callback(self, interaction: discord.Interaction):
        # 檢查權限：只有擁有允許身分組的人可以關閉
        is_staff = any(role.id in ALLOWED_ROLES_IDS for role in interaction.user.roles)
        
        if not is_staff:
             await interaction.response.send_message("您沒有權限關閉此客服頻道。", ephemeral=True)
             return
             
        # 發送確認訊息
        confirm_view = CloseConfirmView(interaction.channel)
        await interaction.response.send_message(
            "⚠️ **確認關閉？**\n點擊下方紅色按鈕將**永久刪除**此頻道，此操作不可逆。",
            view=confirm_view,
            ephemeral=True 
        )

# --- 成為戰隊成員按鈕 (新功能) ---

class TeamMemberButton(discord.ui.Button):
    def __init__(self):
        super().__init__(
            label="點此成為戰隊成員", 
            style=discord.ButtonStyle.green, 
            emoji="✅",
            custom_id="get_team_member_role"
        )
    
    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True, thinking=True)
        
        member = interaction.user
        role = interaction.guild.get_role(DEFAULT_ROLE_ID)
        
        if not role:
            await interaction.followup.send("❌ 錯誤：無法找到目標身分組。請聯繫管理員。", ephemeral=True)
            return

        if role in member.roles:
            await interaction.followup.send(f"您已經是 {role.name} 了，不需要重複領取。", ephemeral=True)
            return

        try:
            # 賦予身分組
            await member.add_roles(role, reason="透過 /成為戰隊成員 按鈕取得")
            await interaction.followup.send(f"恭喜 {member.mention}！您已成功獲得 {role.name}！", ephemeral=True)
        except discord.Forbidden:
            await interaction.followup.send("❌ 錯誤：Bot 權限不足，無法給予身分組。請檢查 Bot 的權限設置。", ephemeral=True)
        except Exception as e:
            await interaction.followup.send(f"❌ 發生未知錯誤：{e}", ephemeral=True)


class TeamMemberView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None) 
        self.add_item(TeamMemberButton())


# --- 定義下拉式選單 (View) 類別 (客服系統) ---

class CustomerServiceSelect(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(label="狙擊槍考試", description="選擇此項進行狙擊槍客服考試。", value="sniper"),
            discord.SelectOption(label="小刀考試", description="選擇此項進行小刀客服考試。", value="knife"),
            discord.SelectOption(label="一般客服考試", description="選擇此項進行一般客服考試。", value="general"),
            discord.SelectOption(label="預設武器考試", description="選擇此項進行預設武器考試。", value="dl"),
        ]
        
        super().__init__(
            placeholder="請選擇您要進行的考試類型...",
            min_values=1, max_values=1, options=options, custom_id="exam_type_select"
        )

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True, thinking=True)
        
        selected_exam = self.values[0]
        exam_name = ""
        exam_prefix = ""

        if selected_exam == "sniper":
            exam_name = "狙擊槍考試"
            exam_prefix = "狙擊槍"
        elif selected_exam == "knife":
            exam_name = "小刀考試"
            exam_prefix = "小刀"
        elif selected_exam == "general":
            exam_name = "一般客服考試"
            exam_prefix = "一般客服"
        elif selected_exam == "dl":
            exam_name = "預設武器考試"
            exam_prefix = "預設武器"
            
        # 1. 取得頻道類別
        category = interaction.guild.get_channel(EXAM_CATEGORY_ID)
        if not category or not isinstance(category, discord.CategoryChannel):
            await interaction.followup.send("❌ **錯誤：** 無法找到指定的考試頻道類別。", ephemeral=True); return

        # 2. 定義新頻道的名稱
        user_name = interaction.user.display_name.replace(" ", "-")
        new_channel_name_raw = f"{exam_prefix}-{user_name}"
        new_channel_name_safe = new_channel_name_raw.lower()
        
        # 3. 定義頻道權限：私人頻道
        everyone_role = interaction.guild.default_role
        overwrites = {
            everyone_role: discord.PermissionOverwrite(view_channel=False),
            interaction.user: discord.PermissionOverwrite(view_channel=True, send_messages=True),
            # 確保 Bot 和允許的身分組可以查看
            interaction.guild.me: discord.PermissionOverwrite(view_channel=True),
        }
        
        # 4. 建立頻道
        try:
            new_channel = await interaction.guild.create_text_channel(
                name=new_channel_name_safe,
                category=category,
                overwrites=overwrites,
                reason=f"{interaction.user.name} 選擇 {exam_name} 建立考試頻道"
            )
            
            # 5. 在新頻道發送歡迎訊息 (附帶關閉按鈕)
            ticket_view = discord.ui.View(timeout=None) 
            ticket_view.add_item(CloseButton())

            await new_channel.send(
                f"{interaction.user.mention} 您好！歡迎進入您的**【{exam_name}】**考試專屬頻道。\n\n**❗請注意：** 請等待考官（擁有客服管理員身分組）進入頻道後，開始您的考試。",
                view=ticket_view
            )

            # 6. 回覆使用者已選擇的通知
            await interaction.followup.send(
                f"您已選擇 **{exam_name}**。已為您建立專屬考試頻道：{new_channel.mention}",
                ephemeral=True
            )

        except discord.Forbidden:
            await interaction.followup.send("❌ **錯誤：** Bot 權限不足，無法在該類別中建立頻道或設置權限。請聯繫管理員。", ephemeral=True)
        except Exception as e:
            await interaction.followup.send(f"❌ **錯誤：** 建立頻道時發生未知錯誤: {e}", ephemeral=True)


class CustomerServiceView(discord.ui.View):
    def __init__(self, *, timeout=180):
        super().__init__(timeout=timeout)
        self.add_item(CustomerServiceSelect())

# --- Bot 事件監聽 ---

@bot.event
async def on_ready():
    print(f"目前登入身份--> {bot.user}")
    try:
        synced = await bot.tree.sync()
        print(f"已同步 {len(synced)} 個指令。")
    except Exception as e:
        print(f"同步指令時發生錯誤: {e}")

@bot.event
async def on_member_join(member: discord.Member):
    # 1. 自動給予身分組
    role = member.guild.get_role(DEFAULT_ROLE_ID)
    if role:
        try:
            await member.add_roles(role)
        except Exception as e:
            print(f"給予身分組時發生錯誤: {e}")

    # 2. 在指定頻道發送歡迎訊息
    channel = member.guild.get_channel(WELCOME_CHANNEL_ID)
    if channel:
        rules_channel_mention = f"<#{RULES_CHANNEL_ID}>"
        welcome_message = (
            f"{member.mention} WELCOME加入NT(台幣)戰隊請到 "
            f"{rules_channel_mention} 查看規則"
        )
        try:
            await channel.send(welcome_message)
        except Exception as e:
            print(f"發送歡迎訊息時發生錯誤: {e}")


# --- 斜線指令定義 ---

def check_allowed_roles():
    async def predicate(interaction: discord.Interaction):
        user_role_ids = [role.id for role in interaction.user.roles]
        
        if set(ALLOWED_ROLES_IDS) & set(user_role_ids):
            return True
        else:
            await interaction.response.send_message("您沒有足夠的權限使用此指令。", ephemeral=True)
            return False
    return app_commands.check(predicate)

# 客服建立指令 (權限限制)
@bot.tree.command(name="客服建立", description="供管理員建立客服面板，並選擇考試類型。")
@check_allowed_roles()
async def customer_service_setup(interaction: discord.Interaction):
    embed = discord.Embed(
        title="📝 客服考試類型選擇",
        description="請透過下方的選單，選擇您希望進行的客服考試類型。請謹慎選擇，這將決定您的考試內容。",
        color=discord.Color.blue()
    )
    
    await interaction.response.send_message(
        embed=embed, 
        view=CustomerServiceView(),
        ephemeral=False
    )

# 成為戰隊成員指令 (權限限制 - 僅限管理員發布此面板)
@bot.tree.command(name="成為戰隊成員", description="發送一個按鈕，讓成員點擊領取戰隊成員身分組。")
@check_allowed_roles()
async def get_team_member_role_command(interaction: discord.Interaction):
    embed = discord.Embed(
        title="✨ 點擊領取您的戰隊成員身分組",
        description="點擊下方的綠色按鈕，即可獲得戰隊成員身分組並加入我們！",
        color=discord.Color.green()
    )
    
    await interaction.response.send_message(
        embed=embed, 
        view=TeamMemberView(),
        ephemeral=False
    )

# 規則指令 (無權限限制 - 開放給所有成員查看)
@bot.tree.command(name="規則", description="顯示台幣戰隊的伺服器團規。")
@check_allowed_roles()
async def rules_command(interaction: discord.Interaction):
    # 格式化團規內容
    rules_description = """
## 1. **如果對面先噁心可以以牙還牙**
## 2. **不能罵戰隊成員**
## 3. **不能刷屏**
## 4. **伺服器暱稱要改成:** `NT_XXX`
## 5. **不能鞭屍，除非對面先鞭**
## 6. **不能乞討**
## 7. **禁止在非聊天室的地方聊天**
## 8. **不能宣傳 DC 連結 (防詐騙)**


---
### 懲罰機制
若違反以上的任何一條規則將送你一支警告
**三支警告**會送一張送往成都的機票讓你飛出去 🔞🔞 🔞

**By 台幣戰隊：））**
"""
    rules_embed = discord.Embed(
        title="📜 戰隊團規 (NT Rules)",
        description=rules_description,
        color=discord.Color.red() 
    )
    
    # 發送嵌入式訊息
    await interaction.response.send_message(
        embed=rules_embed, 
        ephemeral=False # 讓所有成員都能看到
    )

@bot.tree.command(name="身分組", description="ahkai is gay")
@check_allowed_roles()
async def rules_command(interaction: discord.Interaction):
    # 格式化團規內容
    rules_description = """
# 身分組如下
## <@&1438299983437889617>  = <@879214169457565706> (he is gay)
## <@&1438819050447966319> = <@1321314090647289887> 
## <@&1438833089219657738> = <@879214169457565706> 信任的人即可獲得
## <@&1438541532935487620> = 字面意思
## <@&1438539714746388491> = 字面意思
## <@&1438880055655796766> = 字面意思
## <@&1438540387080999054> = 1000訂閱並加入戰隊還要拍宣傳
## <@&1438189565096497284> = 進來就有
## <@&1438879738528534631> = 去 <#1438834072976621619>考試，考過即可獲得
"""
    rules_embed = discord.Embed(
        title="📜 身分組",
        description=rules_description,
        color=discord.Color.red() 
    )
    
    # 發送嵌入式訊息
    await interaction.response.send_message(
        embed=rules_embed, 
        ephemeral=False # 讓所有成員都能看到
    )

# --- 運行 Bot ---
# 請替換成您的 Bot Token
YOUR_BOT_TOKEN = "MTQzODgzMzcxMDM2MjI2MzY0Mw.GrosZ-.syZqhKDptiGMAphC7dnMkPqw_zlxIj3Bpbm06I"
bot.run(YOUR_BOT_TOKEN)
