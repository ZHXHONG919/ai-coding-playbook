// 仅监听当前用户会话。通知内容不传入命令，也不向其他应用发布系统通知。
#import <AppKit/AppKit.h>

static NSString *const ScreenUnlocked = @"com.apple.screenIsUnlocked";

@interface PlaybookEvents : NSObject
@property(nonatomic, copy) NSString *command;
@property(nonatomic, copy) NSString *pending;
@end

@implementation PlaybookEvents
- (void)observeWake:(NSNotificationCenter *)workspace unlock:(NSNotificationCenter *)distributed {
    [workspace addObserver:self selector:@selector(receive:) name:NSWorkspaceDidWakeNotification object:nil];
    [distributed addObserver:self selector:@selector(receive:) name:ScreenUnlocked object:nil];
}

- (void)receive:(NSNotification *)note {
    NSString *event = [note.name isEqualToString:ScreenUnlocked] ? @"unlock" : @"wake";
    dispatch_async(dispatch_get_main_queue(), ^{
        if (self.pending) {
            if (![self.pending isEqualToString:event]) self.pending = @"wake+unlock";
            return;
        }
        self.pending = event;
        // 唤醒时给网络留出恢复时间。只安排一次，不因后续事件不断延后。
        dispatch_after(dispatch_time(DISPATCH_TIME_NOW, 5 * NSEC_PER_SEC), dispatch_get_main_queue(), ^{
            NSTask *task = [NSTask new];
            task.executableURL = [NSURL fileURLWithPath:@"/usr/bin/python3"];
            task.arguments = @[self.command, @"--event", self.pending];
            self.pending = nil;
            NSError *error = nil;
            if (![task launchAndReturnError:&error]) NSLog(@"Playbook 同步启动失败 %@", error);
        });
    });
}
@end

int main(int argc, const char *argv[]) {
    @autoreleasepool {
        if (argc != 2) return 2;
        PlaybookEvents *events __attribute__((objc_precise_lifetime)) = [PlaybookEvents new];
        events.command = [NSString stringWithUTF8String:argv[1]];
        [events observeWake:NSWorkspace.sharedWorkspace.notificationCenter
                     unlock:NSDistributedNotificationCenter.defaultCenter];
        NSLog(@"Playbook 已开始监听唤醒和解锁");
        [NSRunLoop.mainRunLoop run];
    }
    return 1;
}
