function n = ni_params()
% 全关时严格回到理想环路；以下默认值不是晶体管提取结果。
n.A0_dB = [Inf Inf Inf];           % 各级 OTA 开环增益
n.GBW_Hz = [Inf Inf Inf];          % 各级 OTA 单极点 GBW
n.CpOverCi = [0 0 0];              % 各级虚地寄生 / 反馈电容
n.RCscale = [1 1 1];               % 时间常数比例，>1 积分变慢
n.delayError_Ts = 0;               % 主 DAC 延迟偏差；ELD 系数不重调
n.eldGainError = 0;                % 辅助 ELD 路径比例误差
n.dacMismatch = 0;                 % 7 个主 DAC 单元的相对标准差
n.DWA = false;                     % 主 DAC 循环选通
n.jitter_ps = 0;                   % 主 DAC 更新沿 RMS 抖动（一阶小扰动）
n.edgeSkew_ps = 0;                 % 上升/下降沿中心时刻差（一阶小扰动）
n.inputNoise_nVrtHz = 0;           % 连续白噪声单边 ASD，输入等效
n.comparatorOffset_V = zeros(1,7); % 量化器输入参考的七个阈值偏移
n.comparatorNoise_Vrms = 0;        % 量化器输入参考、每拍独立比较噪声
n.gmLinearRange_V = [Inf Inf Inf];% 虚地差模误差的 tanh 软饱和尺度
n.phaseSteps = 64;                % 仅非线性 OTA 使用 RK4；线性项仍精确积分
n.seed = 521521;
end
