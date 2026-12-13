using Microsoft.AspNetCore.Identity;

namespace SmartExport.DataAccess.Entities.Identity;

public class User : IdentityUser<int>
{
    public string? DisplayName { get; set; }
}
